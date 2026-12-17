# Distinguishing CORS from Authentication and CSRF

CORS, authentication, and CSRF protection answer three different questions in a web application. Authentication determines who a request represents; authorization decides what that identity is permitted to do; CSRF protection prevents another website from abusing an authenticated browser to submit unintended actions; CORS governs whether JavaScript running on one origin is permitted to read a response from another origin.

Confusing these three mechanisms easily introduces vulnerabilities. CORS does not authenticate the caller and does not replace authorization. Nor does CORS automatically block all cross-site requests: certain simple requests can be transmitted even when the browser denies the calling page's JavaScript permission to read the response. For endpoints using cookies or credentials automatically attached by the browser, the application still requires CSRF protection.

In input/output security design, use CORS to restrict browser-based cross-origin access via an origin allowlist; enforce server-side authentication and authorization on every request; and use CSRF tokens or equivalent controls for operations relying on automatic credentials such as cookies. These layers complement one another.

## 1. Same-Origin Policy and CORS

Browsers enforce the Same-Origin Policy (SOP) to restrict how a document or script interacts with resources on a different origin. An origin is defined by the tuple of scheme, host, and port. For example, `https://app.example.com` and `https://api.example.com` are two different origins; `http://app.example.com` also differs from `https://app.example.com`.

CORS (Cross-Origin Resource Sharing) is an HTTP response header-based mechanism allowing a server to declare which origins the browser may grant permission to read responses. CORS is neither a server-side firewall nor a request authentication mechanism. It primarily controls script access to responses inside a browser.

For example, a frontend at `https://app.example.com` calls an API at `https://api.example.com`. The API may return:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
~~~

The browser checks this header against the calling page's origin. If the response does not satisfy CORS policy, JavaScript is not allowed to read the response; the request may still have been sent and the server may have executed its side effects.

CORS is enforced only by user agents that implement SOP—primarily browsers. A `curl` command, backend service, or script running outside a browser is not constrained by CORS. Therefore, never use CORS to protect APIs from untrusted clients.

## 2. Authentication: Who Does the Request Belong To?

Authentication verifies the identity or proof supplied by the caller. Depending on the architecture, this proof may be:

- A session cookie issued by the server after login.
- A bearer access token in the `Authorization` header.
- An API key bound to a service/client.
- A mutual TLS certificate or workload identity.
- Request signatures or a machine-to-machine authentication mechanism.

After authentication, the server must perform authorization: verifying whether the principal is permitted to access the specific resource, tenant, record, and action. An authenticated request may still be unauthorized to read another tenant's invoice or delete an object the user does not own.

CORS does not prove identity. The `Origin` header is sent by browsers in certain contexts, yet it is not a credential and can be spoofed by non-browser clients. The server must never equate an allowlisted origin with an authenticated or authorized user.

An API requiring authentication must still verify the session/token and permissions on every request, even when the request arrives from a CORS-allowed frontend. Conversely, requests from origins outside the CORS allowlist can still be sent using non-browser tools; CORS does not replace access control.

## 3. CSRF: Browsers Can Send Credentials Automatically

Cross-Site Request Forgery (CSRF) occurs when an attacker-controlled website causes a victim's browser to send a request to an application where the victim is logged in. If the browser automatically attaches credentials, the server may interpret the request as a legitimate user action.

For example, a user is logged into `bank.example` via a session cookie. They visit a malicious page; that page can build a form submitting a `POST` to a money transfer endpoint. If the browser attaches the cookie and the server does not check CSRF, the operation may execute even though the victim did not intentionally initiate it.

CSRF typically involves credentials automatically sent by the browser, particularly session cookies. Core defenses include:

- Unpredictable CSRF tokens bound to the session or user and verified on the server.
- `SameSite=Lax` or `SameSite=Strict` cookies aligned with product flows; `SameSite=None` must pair with `Secure` and undergo risk assessment.
- Checking `Origin` and/or `Referer` on state-changing requests as a defense-in-depth layer.
- Never using `GET` for state-changing operations.
- Re-confirmation or re-authentication for high-impact actions.

CSRF tokens must be verified server-side and must not be accepted merely for being present. With synchronizer tokens, the server matches the token against the session; with double-submit cookies, the design must include appropriate anti-forgery binding, typically using signed cookies or session binding.

## 4. Why CORS Does Not Replace CSRF Protection

A common misconception is thinking that if the server denies an unfamiliar origin permission to read responses, requests from that origin cannot cause impact. This is false for requests that browsers can send without preflight, such as form submissions using safelisted content types.

Another page can transmit a simple request to the server. The browser may block the script from reading the response due to CORS, yet the server still receives and can process the request. If session cookies are attached and the server lacks CSRF protection, business side effects can still happen.

Example of a cross-site form request that can be sent:

~~~html
<form action="https://bank.example/transfer" method="POST">
  <input name="destination" value="attacker-controlled-account">
  <input name="amount" value="100">
  <button type="submit">Continue</button>
</form>
~~~

CORS can prevent the external page's script from reading the response, yet it is not a mechanism that guarantees the form is never submitted. The server must verify the CSRF token/request origin and authorization before executing the transfer.

Preflight is not a CSRF token either. Preflight can stop the browser from sending certain non-simple requests when the server rejects the origin, method, or headers. However, simple requests can still be sent; and an API may expose other endpoints or accept content types that still process requests. Never design CSRF defenses assuming every malicious request will trigger preflight.

## 5. Comparing the Four Mechanisms

| Mechanism | Question Answered | Where Enforced? | Does Not Replace |
|---|---|---|---|
| Authentication | Who is the caller? | Server or identity provider | Authorization, CSRF, CORS |
| Authorization | What is the caller allowed to do on this resource? | Server/API/service | Authentication, CSRF, CORS |
| CSRF protection | Was the request intentionally initiated by the user in an authenticated context? | Server, combined with browser cookie policy | Authentication, authorization, CORS |
| CORS | Which origin's script does the browser allow to read the response? | Browser based on response headers | Authentication, authorization, CSRF |

A secure system typically needs all four. For instance, an API using session cookies needs authentication, per-resource authorization, CSRF protection for state-changing operations, and a CORS allowlist if the frontend runs on a different origin.

## 6. Simple Requests vs. Preflight

Browsers can send certain simple cross-origin requests without a prior preflight. Safelisted requests are defined by method, headers, and specific `Content-Type` values. Common examples are `GET`, `HEAD`, or `POST` with `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain` meeting Fetch standard conditions.

For non-simple requests, browsers typically send an `OPTIONS` preflight to ask whether the server allows the origin, method, and intended headers. For instance, JSON `POST` requests or requests with an `Authorization` header usually require preflight.

Example preflight:

~~~http
OPTIONS /api/orders HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type, authorization
~~~

An allowing response may include:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Content-Type, Authorization
Access-Control-Max-Age: 600
Vary: Origin
~~~

Preflight is a browser policy check prior to sending a preflight-requiring actual request. It does not authenticate the user and does not prove the actual request carries a CSRF token. The server must still authenticate, authorize, and verify CSRF for the actual request.

## 7. Credentialed CORS and Cookies

When a frontend needs to send cookies or browser-managed credentials to a cross-origin API, the client must enable credentials and the server must explicitly permit that exact origin:

~~~js
const response = await fetch('https://api.example.com/account', {
  method: 'GET',
  credentials: 'include'
});
~~~

The corresponding response must include:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

`Access-Control-Allow-Origin: *` cannot be used for credentialed responses. The server must return the specific allowed origin; if the origin is dynamically selected from an allowlist, include `Vary: Origin` so caches do not reuse one origin's CORS response for another origin.

CORS credential permission does not guarantee cookies will definitely be sent. Cookies remain governed by `SameSite`, `Secure`, domain/path, expiry, and browser third-party cookie policies. `credentials: 'include'` only requests Fetch to use credentials per policy; it does not bypass cookie restrictions.

If frontend and API are genuinely cross-site, cookies often need `SameSite=None; Secure`, which widens the conditions under which browsers send cookies and makes CSRF defense even more critical. Evaluate browser third-party cookie support and consider same-site/BFF architectures where appropriate.

## 8. Bearer Tokens and CSRF

An API using bearer tokens explicitly placed by the frontend in the `Authorization` header is typically less exposed to classic automatic-cookie CSRF, because external sites cannot read another origin's token and HTML forms cannot arbitrarily set that header. Requests carrying `Authorization` usually require preflight when cross-origin.

Even so, do not conclude that every bearer-token API is immune to CSRF. If a token is stored in a cookie, the browser can still send it automatically. If an application automatically fetches a token from a browser-managed location and attaches it to requests, analyze how the token is issued and used. XSS on an allowed origin can also execute requests using tokens held by the page.

Do not store sensitive access tokens where untrusted JavaScript can read them if architecture allows safer alternatives. A BFF or `HttpOnly` session cookie can reduce token exposure to JavaScript, though using cookies reintroduces the need for CSRF protection. Every API still requires authentication and authorization regardless of how tokens are transported.

## 9. Configuring CORS with an Exact Allowlist

An origin consists of scheme, host, and port; it has no path. Match exact origins from configuration rather than using `includes`, boundaryless `endsWith`, or broad domain wildcards.

Illustrative Express configuration example:

~~~js
const allowedOrigins = new Set([
  'https://app.example.com',
  'https://admin.example.com'
]);

app.use('/api', (req, res, next) => {
  const origin = req.get('Origin');
  const allowed = origin && allowedOrigins.has(origin);
  const allowedMethods = new Set(['GET', 'POST', 'PUT', 'DELETE']);
  const allowedHeaders = new Set(['content-type', 'authorization', 'x-csrf-token']);

  if (origin) res.vary('Origin');
  if (allowed) {
    res.setHeader('Access-Control-Allow-Origin', origin);
    res.setHeader('Access-Control-Allow-Credentials', 'true');
  }

  if (req.method === 'OPTIONS' && req.get('Access-Control-Request-Method')) {
    const requestedMethod = req.get('Access-Control-Request-Method').toUpperCase();
    const requestedHeaders = (req.get('Access-Control-Request-Headers') ?? '')
      .split(',')
      .map((header) => header.trim().toLowerCase())
      .filter(Boolean);

    if (!allowed || !allowedMethods.has(requestedMethod) ||
        requestedHeaders.some((header) => !allowedHeaders.has(header))) {
      return res.sendStatus(403);
    }

    res.setHeader('Access-Control-Allow-Methods', [...allowedMethods].join(', '));
    res.setHeader('Access-Control-Allow-Headers', [...allowedHeaders].join(', '));
    res.setHeader('Access-Control-Max-Age', '600');
    return res.sendStatus(204);
  }

  next();
});
~~~

This is a policy example for an API needing credentials from two specific frontends. In production implementations, place CORS middleware ahead of authentication middleware so `OPTIONS` preflight does not require a session/token like business requests; still enforce authentication and authorization on the actual request. If the origin is disallowed, the response carries no CORS permissions; for simple requests, the server still needs CSRF protection because the request may have reached the handler.

If serving only public resources without credentials, `Access-Control-Allow-Origin: *` may be used intentionally. Never combine a wildcard with `Access-Control-Allow-Credentials: true`. Allow only genuinely needed methods/headers; do not reflect every `Access-Control-Request-Headers` value sent by the client.

`Origin: null` can appear from sandboxed documents, `file:`, or certain opaque origins. Do not add `null` to an allowlist unless there is an explicitly evaluated use case; many unrelated websites can create contexts with a `null` origin.

## 10. CORS Is Not Server-Side Access Control

CORS does not block `curl`, mobile apps, server-to-server clients, or scripts running outside browsers. Those clients can send forged `Origin` headers or omit the header altogether. Therefore:

- Never use a CORS allowlist to decide which user/tenant is permitted to access data.
- Never skip authentication because a request comes from a trusted origin.
- Never skip authorization because the browser allowed JavaScript to read a response.
- Never treat a request missing `Origin` as a trusted internal request.
- Never use CORS to govern filesystem, database, or service-to-service access.

To protect internal APIs, use network policies, service identities, mTLS, tokens, authorization policies, and rate limiting per architecture. CORS only governs browser cross-origin access.

## 11. CSRF Tokens, `SameSite`, and Origin Validation

For applications using cookie sessions, select an appropriate CSRF strategy:

### Synchronizer Token

The server generates a session-bound token and provides it to the frontend via HTML or a protected endpoint. The frontend sends the token in a custom header or field per contract; the server matches it against the session's token before executing state-changing operations.

~~~js
await fetch('/api/profile/email', {
  method: 'POST',
  credentials: 'same-origin',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': csrfToken
  },
  body: JSON.stringify({ email: newEmail })
});
~~~

The server must validate the token, session, permission to change the email, and the email input itself. CORS replaces none of these steps.

### `SameSite` Cookies

`SameSite=Lax` generally reduces cookie transmission in certain cross-site subrequests; `Strict` is tighter though it can affect navigation flows; `None` permits cross-site cookies where browsers allow and must pair with `Secure`. `SameSite` is defense-in-depth, not a replacement for CSRF tokens across all architectures.

Distinguish site from origin: two subdomains may be cross-origin yet still same-site under schemeful site semantics. Thus `SameSite` is not an origin allowlist and does not replace CORS.

### `Origin`/`Referer` Validation

For state-changing endpoints, the server may verify that `Origin` matches the exact configured application origin; when absent, policy may validate `Referer` per defined rules. Rejecting unfamiliar origins is a useful additional layer, yet never use `Origin` as authentication because non-browser clients can spoof that header.

## 12. `GET` Should Not Mutate State

`GET`, `HEAD`, and methods designed to be safe should not trigger business state changes. If an endpoint uses `GET` to delete records, change emails, transfer funds, or log out, it can be triggered by links, images, prefetches, crawlers, or other pages.

Use `POST`, `PUT`, `PATCH`, or `DELETE` for state-changing operations per API semantics; still validate CSRF when credentials are automatically sent by browsers. Using a non-`GET` method by itself does not prevent CSRF.

Never use CORS as an excuse to allow `GET` to perform side effects under the assumption that external scripts cannot read the response. The request can still be transmitted and the server can still mutate data.

## 13. Exposed Headers and Cache Behavior

CORS can allow browsers to read specific response headers via `Access-Control-Expose-Headers`. Expose only required headers, such as `X-Request-Id` or `Content-Disposition` when the frontend truly needs them. Never expose session tokens, internal traces, or headers containing sensitive data.

If a response selects `Access-Control-Allow-Origin` dynamically based on the request origin, add `Vary: Origin` so caches differentiate responses by origin. For personalized or credentialed responses, configure `Cache-Control` appropriately; CORS headers do not by themselves prevent shared caches from storing sensitive content.

Preflight caching via `Access-Control-Max-Age` only caches policy decisions inside the browser within browser limits. When updating allowlists, factor in cache duration and client behavior; never treat preflight caching as an authorization revocation mechanism.

## 14. Common Misconfigurations

| Anti-Pattern | Risk | Appropriate Remediation |
|---|---|---|
| Thinking CORS is authentication | An allowed origin may still be an unauthenticated caller | Authenticate tokens/sessions on the server |
| Thinking CORS blocks all cross-site requests | Simple requests can be sent even when browsers block reading responses | CSRF tokens, `SameSite`, and `Origin` validation |
| Using CORS instead of authorization | Logged-in users can access unauthorized resources | Enforce per-resource/tenant permissions |
| Reflecting every `Origin` | Arbitrary websites can be permitted by the browser to read responses | Exact origin allowlist |
| Using `*` with credentials | Browsers reject credentialed CORS responses under this policy | Return specific origin and `Access-Control-Allow-Credentials: true` |
| Using `includes('example.com')` | Spoofed hosts can bypass substring checks | Exact origin parsing/matching |
| Broadly allowing `Origin: null` | Unintended opaque origins are granted access | Reject by default; allow only evaluated exceptions |
| Skipping CSRF because JSON requests trigger preflight | Other endpoints or simple requests can still cause side effects | Protect all cookie-backed state-changing endpoints |
| Checking `Origin` alone as identity | Non-browser clients can spoof the header | Use independent authentication |
| Allowing `GET` to mutate data | Links or resource loads can trigger actions | Use appropriate methods and CSRF protection |
| Forgetting `Vary: Origin` on dynamic origin selection | Shared caches may serve responses with wrong CORS headers | Add `Vary: Origin` and proper cache policies |

## 15. Testing CORS, Authentication, and CSRF

Test each mechanism independently and in combination:

- Valid allowlisted origin: browser can read response per policy.
- Unknown origin: browser cannot read response; server still enforces authentication, authorization, and CSRF per endpoint.
- Request without `Origin`: server does not treat it as trusted identity and still validates credentials.
- `OPTIONS` preflight with valid and invalid methods/headers.
- Credentialed CORS with specific origin; confirm wildcard is never used with credentials.
- Cookie `SameSite`, `Secure`, `HttpOnly`, domain/path, and real browser behavior.
- State-changing requests missing CSRF token, with wrong token, expired token, and token from another session.
- Cross-site form `POST` with safelisted content type; confirm server rejects when CSRF is missing.
- Missing, invalid, or expired bearer token, and principal lacking resource permission.
- `null` origin, different port, different scheme, different subdomain, and spoofed hostname.
- Caching responses across multiple origins and verifying `Vary: Origin`.
- Non-browser client sending spoofed `Origin`; confirm CORS is not used as authorization.

Use browser integration tests to observe CORS enforcement, while also inspecting server-side logs and state to confirm disallowed requests caused no side effects. A CORS error displayed in the console does not prove the server did not process the request.

## 16. Implementation Checklist

- [ ] Clearly separate authentication, authorization, CSRF protection, and CORS in the threat model.
- [ ] Authenticate sessions/tokens on the server for every protected endpoint.
- [ ] Enforce permissions per resource, tenant, and action; never rely on origin.
- [ ] Configure CORS using an exact origin allowlist with scheme, host, and port.
- [ ] Never reflect `Origin` arbitrarily; reject `null` by default unless part of an evaluated use case.
- [ ] For credentialed CORS, return a specific origin and `Access-Control-Allow-Credentials: true`; never use wildcards.
- [ ] Add `Vary: Origin` when responses select allow-origin dynamically.
- [ ] Allow only needed methods/headers and handle `OPTIONS` preflight before session-requiring middleware.
- [ ] Use CSRF tokens for cookie-based state-changing requests; combine with `SameSite` and `Origin`/`Referer` validation.
- [ ] Never allow `GET`/`HEAD` to perform business state mutations.
- [ ] Never treat preflight or custom headers as a complete CSRF defense.
- [ ] Restrict exposed headers and configure caching for personalized responses.
- [ ] Test simple requests, preflight, credentialed CORS, CSRF tokens, browser cookie behavior, and non-browser clients.
- [ ] Verify the server creates no side effects when CSRF/authentication/authorization fails.

CORS decides whether a browser allows scripts on another origin to read responses; authentication determines who the caller is; authorization determines what the caller is permitted to do; CSRF protection stops browsers from submitting unintended actions with automatic credentials. Implement each mechanism within its proper boundary and test independently. No CORS policy can replace server-side authentication, authorization, or CSRF verification.
