# Designing CSRF Defense

CSRF (Cross-Site Request Forgery) occurs when a browser sends a request with the user's privileges to an application where the user is logged in, while that request was triggered from another website. The attacker typically does not need to know the password or read the response. Simply having the browser automatically attach the session cookie to a state-changing request can cause the application to perform an unintended action.

Designing CSRF defense must therefore start from how the application authenticates users and how the browser transmits credentials. This exercise establishes a policy for applications using session cookies, then extends it to SPAs, APIs, and third-party redirect flows.

## Objectives

After this lesson, you will be able to:

- Describe the conditions for a successful CSRF request and explain why the Same-Origin Policy does not automatically prevent it.
- Select and implement CSRF tokens suitable for applications using session cookies.
- Combine `SameSite`, `Origin`/`Referer` checks, Fetch Metadata, and CORS in their proper roles.
- Identify endpoints needing protection, controlled exceptions, and common vulnerability pitfalls.
- Build a test suite proving legitimate requests are accepted and forged requests are rejected.

## 1. Identifying the Threat

Suppose a user is logged in to `https://bank.example.com`. The server issues a session cookie:

```http
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

While still logged in, the user opens a page controlled by an attacker at `https://attacker.example.com`. That page can construct a form submitting a fund transfer request:

These two hosts have different origins but belong to the same site. Therefore, a `SameSite=Lax` cookie may still be sent in requests from the attacker subdomain to the application, and `Sec-Fetch-Site` may carry the value `same-site`. A rule that only blocks `cross-site` will miss this scenario; the application still needs exact origin verification and a CSRF token.

```html
<form action="https://bank.example.com/api/transfers" method="POST">
  <input name="destination" value="attacker-account">
  <input name="amount" value="5000000">
  <button type="submit">Continue</button>
</form>
<script>
  document.forms[0].submit();
</script>
```

If the session cookie is sent with the request and the server checks only the cookie, the server may treat this as an action from the authenticated user. The attacker does not need to read the response to cause a state change.

The Same-Origin Policy (SOP) restricts how one origin reads data from another origin. It does not forbid every website from initiating cross-origin requests. HTML forms and certain simple requests can still be sent. CORS also primarily controls response reading rights and the sending of preflighted requests; CORS does not automatically prevent a cross-origin form from sending a simple request.

CSRF generally requires all of the following conditions simultaneously:

1. The browser holds credentials bound to the target, such as a session cookie.
2. The browser automatically transmits those credentials in the context of a request initiated by another page.
3. The server accepts the request without adequately verifying the origin or user intent.
4. The request can cause a state change or sensitive action.

CSRF is not the same as XSS. CSRF exploits credentials automatically sent by the browser; XSS allows untrusted code to run in the application's origin. An XSS vulnerability can often bypass CSRF defenses because same-origin scripts can read tokens and submit valid requests. Consequently, CSRF defense must accompany XSS mitigations such as output encoding, CSP, and Trusted Types.

## 2. Classifying Requests Requiring Protection

Inventory endpoints before writing middleware. Every request capable of changing state must use an unsafe method and pass CSRF validation when authenticated via cookies.

| Request Group | Example | Policy |
|---|---|---|
| Reading data | `GET /profile`, `GET /transfers` | No state changes; never use CSRF tokens to legitimize write operations over GET |
| Creating or updating | `POST /transfers`, `PATCH /profile` | Mandatory CSRF validation |
| Deleting or altering privileges | `DELETE /devices/123`, `POST /users/123/roles` | Mandatory CSRF validation and access control checks |
| Logout | `POST /logout` | CSRF-protected so external pages cannot force users to log out |
| Login | `POST /login` | Consider login CSRF; use pre-authentication token and rotate session after login |
| Provider callbacks | OAuth callbacks, payments, webhooks | Use protocol-specific verification; do not create blanket bypass exceptions |

`GET`, `HEAD`, and `OPTIONS` must retain safe semantics: never transfer funds, delete data, change email, grant permissions, or log out. If an endpoint writes data over GET, browsers, crawlers, preview bots, or embedded links can trigger that action without explicit user intent. Changing the method to POST is necessary but insufficient; POST must still be protected.

## 3. Designing Defense in Depth

A practical policy typically combines the following layers:

| Layer | How It Works | Role and Limitations |
|---|---|---|
| CSRF token | Server issues unpredictable tokens and verifies them on write requests | Primary intent-verification layer for session-cookie apps |
| `SameSite` cookie | Restricts cross-site contexts where cookies are sent | Reduces attack surface; does not replace tokens, especially with same-site subdomains or valid cross-site flows |
| `Origin`/`Referer` | Compares source origin against configured application origin | Blocks requests from untrusted sources; must compare exact origins |
| Fetch Metadata | Relies on `Sec-Fetch-Site` and related headers | Identifies cross-site requests without guessing from URLs |
| Custom headers and strict CORS | Requires client to send headers like `X-CSRF-Token` | Prevents plain HTML forms from producing equivalent requests; misconfigured CORS can still open paths to cross-origin scripts |
| Method and content-type control | Accepts only HTTP methods and content types matching the API contract | Reduces unexpected request paths; not a standalone authentication layer |

Tokens are the primary verification layer. `SameSite`, source checks, and Fetch Metadata provide independent signals that block forged requests early and surface misconfigurations.

### 3.1. Session Cookie Configuration

For standard applications, session cookies should have these attributes:

```http
Set-Cookie: __Host-session=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

- `Secure` sends the cookie only over HTTPS.
- `HttpOnly` prevents JavaScript from reading the session cookie value directly.
- `SameSite=Lax` generally suits web applications with navigations from external links that do not require cookies in most cross-site embedded requests.
- The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute; this binds the cookie strictly to the host that set it.

`SameSite=Strict` restricts cookie sending in many navigations originating from external sites, which can disrupt returning to the application after external link logins. `SameSite=None` permits cookies in cross-site contexts and must be paired with `Secure`; use it only when the architecture truly needs it, such as certain embedded or integrated flows. When using `None`, tokens and source checks are even more critical.

`SameSite` relies on the site concept, not origin. Two hosts like `app.example.com` and `untrusted.example.com` can be considered same-site while remaining different origins. Thus, do not treat `Sec-Fetch-Site: same-site` or `SameSite` cookies as proof that a request came from the legitimate application. Check exact origins and bind cookies to appropriate hosts.

### 3.2. Synchronizer Token Pattern for Server-Side Sessions

This is the preferred choice when the server manages sessions. The server creates a random token using a cryptographic random number generator, binds it to the authenticated session, and accepts write requests only when the client submits that token back.

Processing flow:

1. After creating a session, the server generates a strong token, e.g., 32 random bytes, and stores it in the session.
2. For HTML pages, the server embeds the token in a hidden input or page data readable only by the application's origin.
3. For SPAs, the client fetches the token from a same-origin endpoint, e.g., `GET /api/csrf-token`; the response sets `Cache-Control: no-store`.
4. The client sends the token in a hidden field or `X-CSRF-Token` header when performing POST, PUT, PATCH, or DELETE.
5. Middleware extracts the token from the specified location, compares it against the session token, and rejects if missing or mismatched.

HTML form example:

```html
<form action="/profile/email" method="POST">
  <input type="hidden" name="_csrf" value="<server-issued-token>">
  <input type="email" name="email" required>
  <button type="submit">Update email</button>
</form>
```

SPA request example:

```javascript
const response = await fetch("/api/profile/email", {
  method: "PATCH",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": csrfToken
  },
  body: JSON.stringify({ email: "new@example.com" })
});
```

Tokens must be unpredictable, bound to the session, and checked on the server. Never use fixed values, timestamps, user IDs, or Base64-encoded predictable tokens. Never place tokens in URLs since URLs can appear in browser history, server logs, or `Referer` headers. Never log tokens. In SPAs, keep tokens in application memory; avoid persistent storage if unnecessary.

When comparing tokens, use a constant-time comparison function if provided by the platform. Rotate the session ID and token upon login, logout, or privilege elevation. Generating a new token per request is not strictly necessary: per-session tokens are easier to support across multiple tabs and back navigation. If choosing per-request tokens, explicitly handle multi-tab usage, request retries, and back/forward cache.

### 3.3. Double-Submit Cookie for Stateless Architectures

If the server does not store CSRF state in a session, a double-submit cookie can be used. The server places a token in a cookie and requires the client to send the same value in a header or body. The server compares both values.

Example:

```http
Set-Cookie: __Host-csrf=<nonce.signature>; Path=/; Secure; SameSite=Lax
```

The client reads the CSRF cookie (this cookie omits `HttpOnly` if JavaScript needs to read it) and echoes it in `X-CSRF-Token`. The server verifies that the header value matches the cookie and validates the token's HMAC signature. The signature should bind the nonce to the session or authentication context using a secret key known only to the server.

Do not use naive double-submit that merely compares two strings if an attacker could set cookies via an untrusted subdomain, cookie injection, or another cookie-writing vector. In that scenario, the attacker could pre-select a cookie value and send the matching value in a forged request. Signed tokens bound to the session mitigate this risk. The `__Host-` cookie must be set properly with `Secure`, `Path=/`, and no `Domain`.

Double-submit and synchronizer tokens are distinct designs. Choose deliberately based on session storage capabilities, how clients obtain tokens, and domain trust models. Never issue a token in a cookie and assume the cookie alone stops CSRF.

### 3.4. Checking Origin and Referer

For write requests from browsers, inspect the `Origin` header and use `Referer` as a fallback when `Origin` is absent. Compare the scheme, host, and port tuple against the configured canonical origin, e.g., `https://bank.example.com`.

Validation rules:

- Parse headers with a standard URL parser, then compare normalized origins.
- Reject mismatched origins, `null` origins, and unparseable values.
- Never use substring checks like `endsWith("example.com")`, `includes("bank.example.com")`, or prefix matching. These easily accept spoofed hosts like `bank.example.com.attacker.net`.
- Do not derive the expected origin directly from client-sent `Host` or `X-Forwarded-Host` headers. Use trusted configuration; behind a reverse proxy, trust only headers rewritten by controlled proxies.
- If both `Origin` and `Referer` are absent on a browser endpoint using session cookies, a strict policy should reject. If supporting non-browser clients, design a dedicated authentication mechanism for them rather than carving out exceptions for cookie endpoints.

`Referer` may be truncated or stripped by privacy policies. Thus, source checks do not replace CSRF tokens. Clearly define behavior when headers are absent and test across supported browsers, proxies, and navigation flows.

### 3.5. Using Fetch Metadata

Modern browsers can send headers such as:

```http
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
```

`Sec-Fetch-Site` indicates the relationship between the initiating origin and destination: `same-origin`, `same-site`, `cross-site`, or `none`. On cookie-authenticated state-changing endpoints, requests with `Sec-Fetch-Site: cross-site` can be rejected immediately. For `same-site`, still verify `Origin` because another subdomain may be untrusted. For `none` or absent headers, apply a defined compatibility policy; do not assume by default that the request is safe.

Fetch Metadata is a supplementary layer because not all clients send these headers. Older clients, automation tools, or special flows may omit them. Tokens and source checks remain foundational.

## 4. CSRF Validation Middleware

Place the check in a shared layer before controllers execute side effects. Every entry point to the same write operation must pass through this policy, including HTML routes, APIs, admin tasks, and auxiliary endpoints.

Pseudocode for an application using session cookies and synchronizer tokens:

```text
SAFE_METHODS = { GET, HEAD, OPTIONS }

csrfGuard(request):
    if request.method in SAFE_METHODS:
        continue

    session = requireAuthenticatedSession(request)

    if request.header("Sec-Fetch-Site") == "cross-site":
        reject(403)

    source = request.header("Origin")
    if source is absent:
        source = originOf(request.header("Referer"))

    if source is absent or source != CONFIGURED_APP_ORIGIN:
        reject(403)

    suppliedToken = request.header("X-CSRF-Token")
    if suppliedToken is absent and request.isHtmlForm:
        suppliedToken = request.formField("_csrf")

    if suppliedToken is absent:
        reject(403)

    if not constantTimeEqual(suppliedToken, session.csrfToken):
        reject(403)

    continue
```

This is illustrative logic; implementations must use the framework's session API, request parser, and constant-time comparison. Read tokens only from locations permitted by the endpoint contract. Never accept tokens from query strings automatically. Middleware must run after form body parsing is possible yet before any state modifications. For JSON APIs, prefer custom headers to avoid parsing bodies solely to look for tokens.

Do not bypass CSRF broadly by method name or URL patterns. If a route is genuinely a callback from an external system, verify signatures, state, nonce, or corresponding protocol proofs on that route. Document the exception reason, scope the endpoint tightly, and write dedicated tests.

## 5. CORS and Custom Headers in SPAs

SPAs using session cookies can require all write requests to send `X-CSRF-Token`. A cross-origin HTML form cannot set this custom header on its own. A cross-origin script attempting to send that header triggers a CORS preflight; the server permits only trusted origins.

Example CORS configuration for a specific frontend:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST, PATCH, DELETE
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Vary: Origin
```

When credentials are enabled, never use `Access-Control-Allow-Origin: *`. Respond only with origins on a configured allowlist; never reflect arbitrary client-sent `Origin` values. Restrict methods and headers to actual requirements.

Custom headers and strict CORS protect browser-based APIs, yet do not turn CORS into the sole CSRF control. CORS does not block all simple requests; forms can send `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain`. If an endpoint accepts only JSON, check exact `Content-Type` and reject unsupported types. Even so, content-type validation is only an auxiliary layer: tokens and source checks are still required.

If an API authenticates solely via bearer tokens in the `Authorization` header and the browser does not attach that token automatically, cookie-style CSRF risk drops substantially. In that model, focus carefully on token management and XSS prevention. If the bearer token is stored in a cookie, it becomes an automatically sent credential again and requires CSRF defense.

## 6. Special Flows

### Login and Logout

Login CSRF can force a victim to be logged into an attacker-controlled account. If the application has a cookie-based login form, issue a token for the unauthenticated session or a pre-authentication state. After login, issue a new session ID and new token to prevent session fixation. Logout endpoints should use POST and enforce CSRF checks.

### OAuth and Federated Login

OAuth callbacks involve redirects across provider domains. Do not exempt the entire callback or the whole `/auth/*` prefix from CSRF. Use a random `state`, bound to the browser's login transaction, and verify it exactly upon callback return; use PKCE for authorization code flows and validate exact redirect URIs. For OIDC, also verify `nonce` per the designed flow. Test both GET and POST callbacks depending on response mode.

### Payments and Webhooks

Server-to-server webhooks typically do not use user session cookies. Verify signatures over the raw request body, timestamps, and replay protections per provider documentation. Payment callbacks running in the browser are a different flow: never trust browser-sent data to confirm payment; reconcile transaction status server-side with the provider.

## 7. Testing the Policy

Test using two origins: the legitimate application and a spoofed page. Use test accounts, restorable data, and verify both HTTP responses and final database state.

| Scenario | Expectation |
|---|---|
| Same-origin POST with valid session and token | Accepted if user is authorized |
| POST missing token | Rejected with `403` or equivalent CSRF error |
| POST with wrong token or token from another session | Rejected |
| Form from attacker origin sends POST with session cookie | Rejected; no state change |
| Request with mismatched `Origin` | Rejected |
| Cross-site request with `Sec-Fetch-Site: cross-site` | Rejected on cookie-based write endpoint |
| Write request using `GET` | Does not exist or causes no state change |
| SPA sends token header with valid CORS origin | Processed per authentication and authorization |
| Script from non-allowlisted origin triggers preflight | Preflight denied; write request is not executed |
| Session regenerated after login | Old session ID and CSRF token are no longer accepted |
| Both Origin and Referer absent | Per defined policy; cookie-based browser endpoints should reject |

Test additional edge cases: two tabs sharing a session, expired tokens, back/forward navigation, session timeouts, untrusted subdomains, browsers not sending Fetch Metadata, reverse proxies, and external identity provider login flows. A test that verifies only status `403` is insufficient; verify the sensitive action genuinely did not occur.

## 8. Operations and Incident Response

Track rejected request counts per endpoint and reason, such as missing token, invalid token, origin mismatch, or Fetch Metadata reporting cross-site. Never log session cookies, CSRF tokens, or sensitive data. Monitor sudden spikes in rejection rates after changes to domains, proxies, cookies, or login flows to catch misconfigurations.

When deploying onto live systems, diagnostic logs for source checks and Fetch Metadata can be collected before enabling blocking if compatibility assessment is needed. CSRF tokens on write endpoints must be enforced before endpoints execute side effects. When moving to enforcement, monitor error dashboards and critical integration flows. Never create a global bypass mode just to fix a specific callback.

CSRF defenses should also be revisited whenever adding subdomains, new frontends, iframes, SSO, payment gateways, reverse proxies, or new authentication mechanisms. Each change can alter trusted origins, how cookies are sent, or request paths.

## 9. Integrated Exercise

Design defenses for an account management application with features to update email, change password, create API keys, transfer funds, and log out. The application has HTML UI for some pages, a same-origin SPA calling a JSON API, and uses session cookies.

Perform the following steps:

1. Inventory endpoints and classify safe/unsafe methods. Migrate any write operations currently using GET to appropriate methods.
2. Choose session cookie attributes. Explain choosing `Lax`, `Strict`, or `None` based on real navigation flows.
3. Choose synchronizer token or signed double-submit per endpoint group; describe how tokens are issued, stored, transmitted, verified, and rotated.
4. Write the policy for `Origin`/`Referer` and `Sec-Fetch-Site` checks, including handling absent headers and subdomains.
5. Define the CORS allowlist for the SPA, allowed methods, and headers. Demonstrate why CORS does not replace tokens.
6. Specify how login, logout, OAuth callbacks, and webhooks are protected without overly broad exemptions.
7. Write test cases for at least the scenarios in the test table and verify no data modification occurs when requests are rejected.

**Deliverables:** request flow diagram, endpoint and policy table, sample cookie/CORS configuration, middleware pseudocode, along with positive and negative test results.

### Completion Criteria

- All cookie-authenticated state-changing endpoints pass through a unified CSRF policy.
- Tokens have sufficient entropy, are bound to the session or properly signed and bound; missing/invalid tokens are rejected.
- Cookies have appropriate attributes; SameSite policy is justified against product flows.
- Origins are compared exactly; Fetch Metadata and CORS are used in their proper roles.
- No write operations over GET or unjustified verification bypasses exist.
- Test suite demonstrates both valid and forged requests and checks post-response data state.

A good design must answer three questions for every endpoint: which credentials does the browser send, what proves the request originated from the legitimate application, and where does the server reject the request before side effects occur. When these three answers are clear and tested, CSRF defense can be maintained as a consistent policy rather than a fragmented collection of exceptions.
