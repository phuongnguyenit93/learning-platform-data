# SameSite Defense — Reducing CSRF via Cookie Transmission Policies

> **Chapter:** CSRF  
> **Objective:** Understand how the `SameSite` cookie attribute controls when the browser sends cookies in same-site/cross-site contexts; distinguish `Strict`, `Lax`, and `None`; recognize limitations when subdomains share a site yet have different origins; combine `SameSite` with CSRF tokens, `Origin` checks, and Fetch Metadata.

## 1. What Problem Does SameSite Solve?

Session cookies are normally attached automatically by the browser to matching requests. This feature is essential so users can log in once and continue using an application. However, that very automatic cookie-sending behavior enables **Cross-Site Request Forgery (CSRF)**.

Suppose a user is logged into `https://bank.example`. They open another malicious page, which attempts to make the browser send a request to the bank:

```html
<form action="https://bank.example/transfer" method="POST">
  <input type="hidden" name="to" value="attacker">
  <input type="hidden" name="amount" value="1000">
</form>
<script>
  document.forms[0].submit();
</script>
```

If the session cookie is sent with the request and the server does not verify legitimate intent, the bank may process an operation the user did not deliberately request.

The `SameSite` cookie attribute allows the server to instruct the browser to **restrict sending cookies in certain cross-site contexts**. As a result, the session cookie may not be sent when another website initiates a request to the application.

`SameSite` is a browser-side CSRF mitigation layer. It does not authenticate the user, validate request contents, or replace CSRF tokens or server-side authorization.

## 2. Same-Site Differs from Same-Origin

To understand `SameSite`, you must first distinguish **site** from **origin**.

- An HTTP(S) URL's **origin** typically consists of scheme, hostname, and port.
- A **site** under the *schemeful same-site* model typically consists of scheme and registrable domain (eTLD+1), accounting for the Public Suffix List.

Taking `https://app.example.com` as the currently open page:

| Target URL | Same Origin? | Same Site? | Reason |
| --- | --- | --- | --- |
| `https://app.example.com/profile` | Yes | Yes | Same scheme, host, and port |
| `https://api.example.com/data` | No | Yes | Different host, same scheme and registrable domain |
| `https://uploads.example.com/file` | No | Yes | Different subdomain, same site |
| `http://app.example.com/profile` | No | No | Different scheme under schemeful same-site |
| `https://other.example.net` | No | No | Different registrable domain |
| `https://app.example.com:8443` | No | Yes | Port distinguishes origin, not site |

`SameSite` cookies operate on **site**, not origin. Therefore, requests from `uploads.example.com` to `app.example.com` can be considered same-site even though the two hosts are cross-origin.

This introduces an important security limitation: if a subdomain allows user-uploaded content, is compromised, or has XSS, it can become a source of same-site requests to the primary application. `SameSite` does not isolate subdomains belonging to the same site.

## 3. The Three Values: Strict, Lax, and None

The `SameSite` attribute has three primary values:

| Value | General Behavior | Typical Use Cases |
| --- | --- | --- |
| `Strict` | Cookie is only sent in matching same-site contexts | Sensitive sessions or features that do not require cookies immediately when arriving via external links |
| `Lax` | Cookie is sent in same-site contexts and certain safe top-level cross-site navigations | Balanced choice for standard login session cookies |
| `None` | Allows cookies in cross-site contexts if other conditions are satisfied | Cross-site integrations that genuinely require cookies, such as certain iframe or third-party flows |

Examples:

```http
Set-Cookie: session_strict=opaque; Path=/; Secure; HttpOnly; SameSite=Strict
Set-Cookie: session_lax=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: widget_session=opaque; Path=/; Secure; HttpOnly; SameSite=None
```

With `SameSite=None`, cookies require `Secure` in modern browsers. Browsers may also block or partition third-party cookies under privacy policies, so `None` does not guarantee the cookie will always be sent.

When `SameSite` is omitted, many modern browsers default to behavior equivalent to `Lax`. Some browsers previously applied a temporary compatibility exception for newly set cookies lacking `SameSite` during certain top-level POSTs; do not rely on this compatibility behavior. Explicitly declare the desired value and test target browsers.

## 4. Strict: Restricting Cookies to Same-Site Navigation

`SameSite=Strict` is the strictest of the three values. When a user is on another site and clicks a link to the application, the browser normally omits `Strict` cookies on that initial cross-site navigation request.

Example:

```text
User is on https://mail.example.net
    |
    | Clicks link to https://bank.example
    v
Browser performs cross-site navigation
    |
    | SameSite=Strict cookie is not sent in this request
    v
Bank page loads
```

Once the user is on the bank's site, subsequent same-site requests can carry the `Strict` cookie according to its scope.

**Pros:** reduces cross-site requests carrying session cookies.

**Trade-offs:** flows originating from emails, search engines, external links, or identity providers may lack the session on the first navigation. Applications should redesign the UX or use a secure callback/nonce flow rather than loosening cookies arbitrarily.

`Strict` does not protect against same-site requests from less-trusted subdomains. Nor does it stop XSS executing inside the application's own origin.

## 5. Lax: Allowing Safe Top-Level Navigations

`SameSite=Lax` is commonly chosen for login session cookies because it restricts cookies in most cross-site contexts while permitting them on certain safe top-level navigations, typically `GET`.

Example:

```text
External site → click GET link → https://app.example.com
                         |
                         └─ Lax cookie can be sent

External site → form POST  → https://app.example.com/transfer
                         |
                         └─ Lax cookie is usually not sent

External site → iframe/fetch/image → https://app.example.com
                         |
                         └─ Lax cookie is usually not sent
```

"Top-level navigation" refers to navigating the main page, not loading subresources such as iframes, images, or `fetch`. A "safe method" is a method not designed to modify state, typically `GET`.

**Never use GET for state-changing operations.** If `GET` transfers funds, deletes an account, or changes an email, a cross-site navigation can trigger the action even with `SameSite=Lax`.

`Lax` is a mitigation layer, not a guarantee that every CSRF request is blocked. Same-site requests can still send the cookie; the server must still verify intent for sensitive operations.

## 6. None: Permitting Cookies in Cross-Site Contexts

`SameSite=None` allows the browser to send a cookie in cross-site contexts when the cookie and environment meet other requirements:

```http
Set-Cookie: embedded_session=opaque; Path=/; Secure; HttpOnly; SameSite=None
```

A valid use case may be a login widget or service embedded inside iframes across multiple sites. However, third-party cookies may be blocked, partitioned, or require explicit permission mechanisms by the browser. Evaluate browser policies and current storage/authentication architectures.

`SameSite=None` reduces the CSRF protection provided by `SameSite`. If cookies are sent cross-site, the application requires CSRF tokens, `Origin`/`Referer` checks, Fetch Metadata, and server-side authorization commensurate with the risk.

Do not choose `None` merely to fix a "cookie not sent" issue before determining whether the request is same-site or cross-site and why the cookie is being blocked.

## 7. Common Behavior Matrix

The following table assumes the cookie matches Domain/Path, is unexpired, uses HTTPS where required, runs in a browser supporting modern `SameSite`, and has no additional third-party cookie policy blocking it:

| Request Context to Target Site | Strict | Lax | None; Secure |
| --- | --- | --- | --- |
| Same-site request | Sent | Sent | Sent |
| Cross-site top-level GET navigation | Not sent | Sent | May be sent |
| Cross-site top-level POST navigation | Not sent | Not sent under standard Lax rules | May be sent |
| Cross-site Fetch | Not sent | Not sent | May be sent |
| Cross-site Iframe | Not sent | Not sent | May be sent |
| Cross-site Image/subresource | Not sent | Not sent | May be sent |

"May be sent" still depends on cookie policies, Fetch's `credentials` mode, third-party cookie restrictions, partitioning, permissions, and browser conditions. Notably, Fetch defaults to `credentials: "same-origin"`; cross-origin requests need `credentials: "include"` if browser-managed credentials are to be sent.

## 8. SameSite Does Not Replace CSRF Tokens

`SameSite` can block many cross-site requests carrying cookies, but it has limitations:

1. **Same-site siblings:** untrusted subdomains can issue same-site requests to the application.
2. **Lax top-level navigation:** certain cross-site `GET` requests still carry the cookie.
3. **None cookies:** permit cross-site cookies when other policies allow.
4. **Browser and compatibility behavior:** policies may differ by browser version or user settings.
5. **XSS:** malicious scripts running in the same origin can send requests with existing cookies.
6. **Flawed application design:** state-changing `GET` endpoints can still be triggered by navigation.

For state-changing operations, the server should require a **CSRF token** bound to a valid session or request. Example:

```html
<form method="POST" action="/profile/email">
  <input type="hidden" name="csrf_token" value="SERVER_ISSUED_TOKEN">
  <input type="email" name="email" required>
  <button type="submit">Update email</button>
</form>
```

The server must verify the token against the current session before making changes. Do not merely check for field presence; compare the value properly and bind it to the correct session or designed mechanism.

When using AJAX, tokens can be sent via custom request headers. CORS preflight may block cross-origin requests if the server does not allow that header, yet **CORS is not the sole CSRF layer** because HTML forms and simple requests can still be transmitted.

## 9. SameSite and Origin/Referer Validation

For state-changing endpoints, the server can inspect `Origin` and/or `Referer` headers:

```http
Origin: https://app.example.com
Referer: https://app.example.com/settings
```

The server compares the origin against a configured allowlist. Do not use loose suffix checks like `endsWith("example.com")`, as that could accept `attackerexample.com`.

Some requests omit `Origin` or `Referer` due to method, privacy policies, or special contexts. Define clearly how missing headers are handled per endpoint type; for sensitive actions, do not silently skip all checks when headers are missing.

`Origin` checking is a supplementary layer. It does not replace authentication, authorization, or CSRF tokens, and does not help if XSS lets scripts run inside a legitimate origin.

## 10. Fetch Metadata: Identifying Request Context

Modern browsers can send Fetch Metadata headers such as:

```http
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
```

`Sec-Fetch-Site` can carry values such as:

| Value | Meaning |
| --- | --- |
| `same-origin` | Same origin |
| `same-site` | Same site, possibly different origin |
| `cross-site` | Different site |
| `none` | Request without a conventional initiating site, such as certain direct user actions |

The server can use Fetch Metadata to reject unnecessary cross-site requests to sensitive endpoints. For example, a same-origin-only JSON endpoint may reject `Sec-Fetch-Site: cross-site` after evaluating legitimate flows.

Do not mechanically block every cross-site request. A website may need to receive callbacks from payment providers, webhooks, or federated login redirects. Distinguish browser-facing endpoints from server-to-server endpoints; server-to-server webhooks typically do not carry Fetch Metadata headers.

Fetch Metadata is an additional layer, not a replacement for CSRF tokens. For older browsers or clients not sending the headers, applications require explicitly designed fallbacks.

## 11. Subdomains Sharing a Site Without Sharing Trust

Suppose an organization operates:

```text
https://app.example.com       — account application
https://uploads.example.com   — user-uploaded content
https://legacy.example.com    — legacy application
```

All three hosts may belong to the same site under schemeful same-site. If `uploads` allows users to publish HTML or `legacy` has vulnerabilities, requests from those hosts to `app` can still be classified as same-site, and `Lax`/`Strict` cookies may be sent under applicable conditions.

Therefore:

- Do not use `SameSite` as a trust boundary between subdomains.
- Prefer host-only cookies; avoid `Domain=example.com` unless session sharing is required.
- Separate user-uploaded content onto a distinct site/registrable domain when architecture and risk require it.
- Enforce CSRF tokens and `Origin`/Fetch Metadata checks on state-changing endpoints.
- Configure CORS for specific origins rather than trusting all subdomains on the site.
- Prevent XSS in each application; XSS on a sibling origin can still generate same-site requests.

This is one reason `SameSite` should be treated as a **cookie-sending context defense**, not an authorization boundary between applications.

## 12. Federated Login Flows, OAuth, and External Redirects

`Strict` cookies may be omitted on the initial request when a user returns from an external site. This affects several flows:

1. The user leaves the application to sign in at an Identity Provider.
2. The Identity Provider redirects the browser back to the application via a top-level navigation.
3. The application needs to recognize the pending login transaction and complete the callback.

With OAuth/OIDC, do not loosen the primary session cookie to `None` to protect callbacks. Use protocol-level protections such as a transaction-bound `state`, PKCE for authorization code flows, and issuer/redirect URI validation. If the architecture needs a temporary cookie for the callback, scope that cookie narrowly with minimal lifetime and test behavior across target browsers.

`SameSite=Lax` is typically more compatible with top-level GET callbacks; callbacks using POST or other response modes may need different designs. Do not change `SameSite` across all session cookies solely to fix one callback endpoint without assessing CSRF.

## 13. Cookie Configuration and Implementation Examples

### Standard Session Cookie

A common baseline configuration:

```http
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

`__Host-` enforces `Secure`, `Path=/`, and no `Domain` attribute in supporting browsers. This pins the cookie to the exact host, useful when the application does not need to share sessions across subdomains.

### Cross-Site Cookies When Genuinely Needed

```http
Set-Cookie: embedded-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=None
```

Use only when an integration requires cookies in cross-site contexts. Browsers may still block third-party cookies or partition storage; test within target user environments.

### Never Set SameSite Based on Request Input

Do not allow clients to pass arbitrary values that the server uses directly as the `SameSite` attribute. Derive the policy from server configuration and cookie purpose. If multiple cookie types exist, separate names and policies clearly instead of using a single broad-domain cookie for everything.

## 14. Hands-On Lab: Inspecting SameSite in DevTools

Practice across two test sites you control, such as `https://app.example.test` and `https://attacker.example.net`. Use test accounts and dummy data.

### Step 1 — Create Three Cookies

The test server returns:

```http
Set-Cookie: strict_demo=1; Path=/; Secure; HttpOnly; SameSite=Strict
Set-Cookie: lax_demo=1; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: none_demo=1; Path=/; Secure; HttpOnly; SameSite=None
```

Inspect in DevTools → Application/Storage → Cookies. Confirm the browser stored each cookie; `None` cookies require `Secure`.

### Step 2 — Send Requests from Another Site

From the cross-site test page, trigger:

- A form POST to the test endpoint.
- A top-level GET link to the test endpoint.
- A cross-site `fetch` with `credentials: "include"`.
- An iframe pointing to the test endpoint.

In Network, inspect Request Cookies or the blocked reason for each cookie. Expected outcomes match the behavior matrix in Section 7; `None` cookies may still be blocked by third-party cookie policies.

### Step 3 — Compare Same-Site Siblings

If possible, set up two test subdomains under the same registrable domain, such as `app.example.test` and `uploads.example.test`. Send requests from `uploads` to `app`. Observe `Sec-Fetch-Site` and cookies:

- Two distinct origins.
- Both hosts may be classified by the browser as same-site.
- `SameSite` cookies may be sent if Domain/Path match.

### Step 4 — Add a CSRF Token

Add a valid token to POST forms/requests and verify the server rejects missing or invalid tokens. Confirm that `GET` requests do not alter state.

### Step 5 — Inspect Origin and Fetch Metadata

Log `Origin`, `Referer`, and `Sec-Fetch-Site` on requests. Test a server policy permitting only necessary contexts; check legitimate login/callback flows to avoid false blocks.

Results and how browsers display blocked reasons may vary across versions and privacy settings. Do not use production accounts or real cookies in exercises.

## 15. Diagnostics for Unsent Cookies

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Cookie missing in cross-site POST | `SameSite` is `Strict` or `Lax` | Inspect cookie attributes and request context in Network |
| `Lax` cookie present in top-level GET but missing in iframe | Difference between top-level navigation and subresource | Check `Sec-Fetch-Dest`/`Mode` and navigation type |
| `None` cookie not sent | Missing `Secure`, third-party cookie blocking, or partitioning | Check blocked reason, browser settings, and HTTPS |
| Cookie not sent despite same-site | Fetch defaults to `same-origin` credentials across origins; Domain/Path mismatch | Check `credentials` mode and cookie scope |
| Cookie sent from unexpected subdomain | Overly broad `Domain` or same-site host | Prefer host-only; review subdomains and session boundaries |
| Login callback misses session | `Strict` cookie omitted on initial cross-site navigation or callback method differs | Review OAuth/OIDC flow, `SameSite`, and `state`/PKCE |
| CSRF still occurs despite `Lax` cookie | Same-site request, state-changing GET, or server logic flaw | Audit CSRF tokens, methods, `Origin`, and Fetch Metadata |

Do not fix every cookie issue by setting `SameSite=None`. First determine the request context, cookie purpose, cookie scope, and browser policy.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "`SameSite` means same-origin." | `SameSite` is based on site; subdomains can be cross-origin yet same-site. |
| "`Lax` blocks all cross-site requests." | Some safe top-level navigations still send the cookie. |
| "`Strict` protects against subdomain requests." | Subdomains on the same site can still be classified as same-site. |
| "`None` always sends third-party cookies." | Third-party cookie policies and partitioning may block or alter behavior. |
| "`SameSite` replaces CSRF tokens." | It only restricts cookie sending in certain contexts; servers still need CSRF protection. |
| "CORS blocks CSRF." | CORS mainly limits reading responses; forms and simple requests can still be sent. |
| "`HttpOnly` stops XSS." | `HttpOnly` prevents JS from reading cookies; XSS can still call APIs in the active session. |
| "`GET` can modify state because `Lax` omits cookies on POST." | `Lax` can still send cookies on top-level GET; `GET` must be safe and non-mutating. |

## 17. Self-Check Questions

1. How does a site differ from an origin? Why can two subdomains be same-site?
2. How does a `Strict` cookie differ from a `Lax` cookie during top-level navigation from an external site?
3. Why does `Lax` typically allow certain top-level GETs but disallow cross-site POSTs?
4. When might a `None` cookie be needed, and what is the `Secure` requirement?
5. Why does `SameSite` not stop requests from a same-site sibling subdomain?
6. Why should `GET` not be used for state-changing operations?
7. What defense layer does a CSRF token add that `SameSite` does not provide?
8. What does Fetch Metadata `Sec-Fetch-Site` help the server identify?
9. Why should OAuth callbacks be secured at the protocol level rather than loosening all session cookies?
10. If a cookie is absent from a request, which attributes and contexts should be inspected before changing it to `None`?

**Key Takeaway:** `SameSite` governs cookie transmission based on site relationships: `Strict` is most restrictive, `Lax` adds allowance for certain safe top-level navigations, and `None` permits cross-site use when cookie and browser conditions hold. Because site is broader than origin, `SameSite` does not isolate sibling subdomains and does not replace CSRF tokens. Protecting sensitive actions requires combining cookie flags, session-bound tokens, exact `Origin`/`Referer` checks, Fetch Metadata, proper HTTP methods, and server-side authorization.
