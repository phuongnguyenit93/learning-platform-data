# Tokens in cookies

> **Chapter:** Storage security  
> **Module:** Application Security — Browser Security (SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY)

Cookies are a common way for browsers to store and send login session information. An application can place a session identifier or token in a cookie so the server recognizes the user on subsequent requests. This approach leverages cookie security attributes such as `Secure`, `HttpOnly`, and `SameSite`, while introducing an important characteristic: the browser automatically attaches matching cookies to requests. Consequently, tokens in cookies must be designed alongside Cross-Site Request Forgery (CSRF) defenses.

`HttpOnly` prevents JavaScript from reading cookie values via APIs like `document.cookie`, reducing the risk of direct token theft when XSS occurs. However, malicious scripts running in the application's origin can still send requests with cookies and perform actions under the user's session. `HttpOnly` reduces credential extraction, not rendering XSS harmless. Similarly, `SameSite` helps reduce certain cross-site requests but does not replace CSRF tokens, `Origin` checks, or server-side authorization.

This lesson analyzes how to store tokens in cookies, choose cookie attributes, control CSRF, manage token lifecycles, and test real-world browser behavior.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish session identifiers, opaque tokens, and JWTs when stored in cookies.
2. Explain how browsers send cookies and the scope of host/domain/path.
3. Configure `Secure`, `HttpOnly`, `SameSite`, and cookie prefixes appropriately.
4. Understand why `HttpOnly` reduces token theft risk without preventing XSS from performing actions.
5. Identify CSRF arising from automatic cookie transmission.
6. Combine `SameSite`, CSRF tokens, `Origin` validation, and Fetch Metadata.
7. Distinguish cookie credentials from the `Authorization` bearer header.
8. Design access tokens, refresh tokens, rotation, expiration, and revocation.
9. Handle fetch credentials, CORS, and third-party cookie restrictions.
10. Build a checklist and test suite for tokens in cookies.

## 2. What is a token in a cookie?

A cookie is a name/value pair set by the server via a `Set-Cookie` response header. The browser stores the cookie according to its attributes and sends it back on matching requests. The value may be:

- **Session identifier:** an unpredictable random string used to look up the session on the server.
- **Opaque access token:** a string carrying no direct meaning, looked up or verified by the server via separate state.
- **JWT:** a signed token with structured claims, whose signature and required claims are verified by the server.

Example:

~~~http
Set-Cookie: __Host-session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
~~~

On the next request, the browser may send:

~~~http
Cookie: __Host-session=RANDOM_OPAQUE_VALUE
~~~

JavaScript does not need to read the cookie value for the browser to send it. This is an advantage for the `HttpOnly` session cookie model, and also the reason cookies need CSRF defense: requests can carry credentials even when triggered from another page.

## 3. Session identifiers, opaque tokens, and JWTs

| Value type | Server processing | Advantages | Trade-offs |
| --- | --- | --- | --- |
| Random session identifier | Look up session on server | Convenient revocation, rotation, and session control | Requires storing session state on the server or in a session store |
| Opaque token | Look up or introspect by token | Does not expose claims to the client; centrally revocable | Requires state or an introspection/verification service |
| Signed JWT | Verify signature and claims | Can be verified without a session lookup on every request | Harder to revoke without a denylist/version/session state; claims can stay stale until expiration |

JWTs are typically signed rather than encrypted by default. Anyone holding the token can usually decode the header/payload and read the claims. Do not put passwords, secrets, or unnecessary personal data in a JWT under the assumption that a signature hides the contents.

Placing a JWT inside an `HttpOnly` cookie does not turn the JWT into an opaque token. It only changes how the browser stores and transmits the credential. The server must still verify allowed algorithms, signature, issuer, audience, expiration, and required claims.

## 4. Browsers send cookies automatically

When sending a request, the browser selects cookies based on host/domain, path, `Secure`, `SameSite`, partitioning, and other rules. The application does not need JavaScript to manually attach the token to each request.

This is convenient for session-based web apps and Backends for Frontends (BFF). However, if a malicious page causes the browser to send a request to the application, cookies can still be attached if the request matches cookie rules. The server cannot conclude that a request carrying a cookie means the user intentionally clicked a button inside the application.

This is the core threat model of CSRF. Treat cookies as credentials transported automatically by the browser and verify request intent with an appropriate anti-CSRF layer instead.

## 5. Cookie scope: host, Domain, Path, and port

Cookies are not partitioned by the origin tuple like `localStorage`:

| Attribute | Effect |
| --- | --- |
| Host-only (no Domain) | Cookie is sent only to the host that set it |
| Domain | Allows the cookie to apply to the domain and matching subdomains |
| Path | Restricts request paths receiving the cookie; not a strong security boundary |
| Port | Not a component of cookie scope |
| Secure | Restricts sending the cookie over secure transport per browser rules |

If an application sets `Domain=example.com`, matching subdomains can receive the cookie. This widens the trust scope: an old, taken-over, or third-party-controlled subdomain can affect domain-wide cookies in certain scenarios.

Prefer host-only cookies by omitting the `Domain` attribute. Do not use `Path` as a mechanism to isolate secrets between two applications on the same host; `Path` mainly determines which requests carry the cookie.

## 6. Secure

The `Secure` attribute requires the browser to send the cookie only over secure transport according to cookie rules:

~~~http
Set-Cookie: session=opaque; Secure
~~~

Production authentication cookies should include `Secure`. This remains necessary even when a website has enabled HSTS, because cookies can exist on other hosts or environments outside HSTS scope, and HSTS does not replace cookie attributes.

Do not remove `Secure` to fix login issues over HTTP. Fix the HTTPS environment, certificates, proxies, or callback URLs instead. In local development, use local HTTPS or an intentional dev environment configuration; never copy insecure cookies into production.

## 7. HttpOnly

`HttpOnly` prevents JavaScript from accessing the cookie via `document.cookie`:

~~~http
Set-Cookie: session=opaque; Secure; HttpOnly
~~~

If the application has XSS, scripts running in the origin can read `localStorage` or non-`HttpOnly` cookies. `HttpOnly` prevents scripts from directly reading the session cookie, reducing the likelihood an attacker can extract the credential for reuse on another device.

However, `HttpOnly` does not prevent that script from:

- Sending `fetch` or form requests to the same-origin server.
- Calling APIs under the currently logged-in session.
- Reading responses that the origin allows scripts to read.
- Altering page content or manipulating the user.
- Performing actions permitted to the current user if the server lacks additional confirmation steps.

Therefore, `HttpOnly` mitigates token exfiltration risk; XSS prevention still requires output encoding, safe DOM APIs, CSP, Trusted Types, and dependency controls. Sensitive actions may require re-authentication or step-up authentication.

JavaScript also cannot read the `Set-Cookie` header from a fetch response because it is a forbidden response header. Do not design frontends around reading `HttpOnly` cookie values from responses.

## 8. SameSite

`SameSite` controls whether the browser sends cookies on requests according to site context:

| Value | General behavior | Considerations |
| --- | --- | --- |
| Strict | Does not send cookie in cross-site contexts | Stronger protection, but may break external links, SSO, or callbacks |
| Lax | Allows cookie on certain safe cross-site top-level navigations, typically GET; restricts many cross-site subresources and iframes | Reasonable default for many session cookies |
| None | Allows sending in cross-site contexts if other conditions are met | Must be paired with `Secure`; can still be blocked or partitioned by third-party cookie policies |

`SameSite` is based on the concept of **site**, not **origin**. Two different subdomains can be cross-origin yet same-site if their schemeful site matches. Thus, `SameSite` does not block every cross-origin request; an untrusted same-site subdomain may still sit within the same-site context.

Declare `SameSite` explicitly rather than relying on varying browser defaults or compatibility changes. Do not set `SameSite=None` just to fix a bug without evaluating cross-site embedding needs and third-party cookie policies.

## 9. SameSite and top-level navigation

With `Lax`, cookies are typically sent on safe cross-site top-level navigations such as GET, but omitted on many cross-site subresource, iframe, or POST requests. Some browsers have temporary compatibility behavior for cookies without an explicit `SameSite` attribute on POST requests immediately after creation; do not rely on this exception as a security contract.

This leads to two principles:

- Never use GET to modify state such as transferring funds, deleting accounts, changing emails, or updating permissions.
- Test login callbacks, OAuth/OIDC, SSO, and payment flows with real `SameSite` behavior; a cross-site POST callback may not carry a `Lax` cookie as legacy apps expected.

If a flow requires a cross-site cookie, design a dedicated cookie with `SameSite=None; Secure` and add `state`/`nonce`, CSRF protection, and appropriate origin validation. Do not downgrade `SameSite` on the entire session cookie just to make one callback endpoint work.

## 10. Cookie prefixes __Host- and __Secure-

Modern browsers support cookie prefixes to enforce specific conditions:

| Prefix | Main requirements | Benefit |
| --- | --- | --- |
| `__Secure-` | Cookie must have `Secure` and be set from a secure context | Reduces risk of a same-named cookie being set over an insecure connection |
| `__Host-` | Must have `Secure`, `Path=/`, and no `Domain` | Binds the cookie to the host that set it, disallowing broader domain cookies |

Session cookie example:

~~~http
Set-Cookie: __Host-session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
~~~

Do not add `Domain` to a `__Host-` cookie. Prefixes may be ignored by older unsupported browsers, so configure cookies properly and test across your browser matrix.

## 11. Recommended session cookie configuration

For an HTTPS web application using a host-only session cookie, a reasonable starting point is:

~~~http
Set-Cookie: __Host-session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
~~~

Meaning:

- `__Host-session`: prefixed cookie requiring host-only, `Secure`, and `Path=/`.
- `RANDOM_OPAQUE_VALUE`: random session identifier, not predictable information.
- `Path=/`: sent to routes on the host.
- `Secure`: sent only over secure transport.
- `HttpOnly`: JavaScript cannot read the value directly.
- `SameSite=Lax`: reduces certain cross-site requests carrying the cookie.
- `Max-Age=1800`: browser cookie lifetime of 30 minutes; the server must still check session expiry independently.

If sessions require idle timeouts and absolute lifetimes, store those timestamps on the server. Do not rely solely on browser `Max-Age` to decide whether a session is still valid.

## 12. Setting cookies in Express example

Example using an opaque session identifier:

~~~js
app.post("/login", async (req, res) => {
  const user = await authenticate(req.body);
  if (!user) {
    return res.status(401).json({ error: "invalid_credentials" });
  }

  // Create a new server-side session after successful authentication.
  const sessionId = await createServerSession(user.id);

  res.cookie("__Host-session", sessionId, {
    path: "/",
    secure: true,
    httpOnly: true,
    sameSite: "lax",
    maxAge: 30 * 60 * 1000
  });

  return res.status(204).end();
});
~~~

Omit `Domain` to keep the cookie host-only. `sessionId` must be generated using a cryptographically secure random source with sufficient entropy, stored/looked up safely, and never reuse pre-login sessions. After authentication, rotate the session identifier to mitigate session fixation.

This example illustrates the flow; real applications require rate limiting, login controls, CSRF protection for appropriate endpoints, error handling, and secure session storage.

## 13. Tokens in cookies and CSRF

CSRF occurs when another website causes the browser to send a request to an application where the user is logged in. Because the browser automatically attaches matching cookies, the server can receive a request with a valid session even though the user never intentionally performed the action in the application.

Dangerous example:

~~~html
<form action="https://bank.example.test/transfer" method="POST">
  <input name="to" value="attacker">
  <input name="amount" value="100">
  <button type="submit">Continue</button>
</form>
~~~

If the endpoint relies solely on the session cookie without proper CSRF checks, the browser can send the cookie with the form request. The fact that the attacker cannot read the response due to SOP/CORS does not stop a side-effecting request from being sent.

Every state-changing endpoint must verify legitimate intent, use appropriate HTTP methods, and not rely solely on the presence of a cookie.

## 14. Preventing CSRF with synchronizer tokens

With server-side sessions, the synchronizer token pattern is typically straightforward to control:

1. The server generates a CSRF token bound to the session.
2. The token is rendered in HTML or returned via a same-origin endpoint.
3. The frontend sends the token in a hidden form field or custom header.
4. The server compares the received token against the session-bound token.
5. Requests missing or mismatching the token are rejected.

Form example:

~~~html
<form method="POST" action="/profile/email">
  <input type="hidden" name="csrfToken" value="TOKEN_FROM_SERVER">
  <input type="email" name="email">
  <button type="submit">Update email</button>
</form>
~~~

Server verification example:

~~~js
const { timingSafeEqual } = require("node:crypto");

function constantTimeTokenEqual(expected, supplied) {
  const expectedBytes = Buffer.from(expected, "utf8");
  const suppliedBytes = Buffer.from(supplied, "utf8");
  return expectedBytes.length === suppliedBytes.length &&
    timingSafeEqual(expectedBytes, suppliedBytes);
}

function verifyCsrf(req, res, next) {
  const expected = req.session?.csrfToken;
  const supplied = req.body?.csrfToken || req.get("X-CSRF-Token");

  if (typeof expected !== "string" || typeof supplied !== "string" ||
      !constantTimeTokenEqual(expected, supplied)) {
    return res.status(403).json({ error: "csrf_validation_failed" });
  }
  next();
}
~~~

The example converts both tokens to `Buffer` and checks lengths before calling Node.js's `timingSafeEqual` primitive. The token must be sufficiently random, bound to the session, and not sourced from anything an attacker can control. Real middleware must be placed after the body parser and session middleware.

## 15. Double-submit cookie pattern

Another option is double-submit cookies: the server places a separate CSRF token in a cookie, and the client sends the same value in a custom header or form field. The server checks that the two values match.

Simple pattern:

~~~http
Set-Cookie: __Host-csrf=RANDOM_CSRF_VALUE; Path=/; Secure; SameSite=Lax
~~~

~~~http
POST /api/profile
Cookie: __Host-session=...; __Host-csrf=RANDOM_CSRF_VALUE
X-CSRF-Token: RANDOM_CSRF_VALUE
~~~

In this example, the CSRF cookie omits `HttpOnly` so JavaScript can read and copy it into the header; an alternative design can bootstrap the token via a response body. Never reuse the session token as the CSRF token.

Naive double-submit can suffer from cookie injection or subdomain compromise. Prefer signed double-submit tokens bound to the session, or synchronizer tokens when the server maintains session state. Compare tokens server-side and validate token format/origin; merely comparing two arbitrary strings is insufficient for every threat model.

## 16. Checking Origin, Referer, and Fetch Metadata

For state-changing requests, the server can validate the `Origin` header against an exact origin allowlist. If `Origin` is absent on certain request types, `Referer` may be used according to policy, with explicit handling for missing headers.

Fetch Metadata provides headers such as `Sec-Fetch-Site`, `Sec-Fetch-Mode`, and `Sec-Fetch-Dest` to help the server identify request context:

~~~http
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
~~~

For instance, the server can reject cross-site requests to sensitive endpoints if business logic does not require that flow. However, Fetch Metadata is an additional layer; provide a fallback for browsers/clients that omit these headers and controlled allowlist exceptions for OAuth, payments, or legitimate integrations.

Do not validate `Origin` using substring checks like `endsWith("example.com")`. Parse the URL and compare exact scheme, host, and port against trusted origins.

## 17. SameSite is a defense-in-depth layer

`SameSite=Lax` or `Strict` can reduce cookie transmission in many cross-site contexts. However, it should not be treated as the sole anti-CSRF defense:

- Same-site cross-origin relationships can still exist across subdomains.
- A taken-over or XSS-affected subdomain on the same site can issue same-site requests.
- Certain top-level navigation flows still send `Lax` cookies.
- `SameSite=None` is needed for some cross-site integrations and increases CSRF exposure.
- Browsers may apply varying third-party cookie blocking or partitioning rules.

Combine `SameSite` with CSRF tokens, `Origin`/`Referer` validation, Fetch Metadata, and the rule against state changes via GET. Choose `SameSite` based on product flows rather than using it as a replacement for a CSRF defense model.

## 18. CORS does not replace CSRF protection

CORS determines whether JavaScript on another origin is permitted to read a cross-origin response. It is not a mechanism to prevent state-changing requests from being sent.

A cross-site HTML form can submit a simple request to the server even if the browser prevents the attacker's page from reading the response. Therefore:

- Do not rely on CORS to prevent all CSRF.
- Do not enable permissive `Access-Control-Allow-Origin` on credentialed APIs.
- For credentialed CORS, use specific origins and `Access-Control-Allow-Credentials: true`.
- Enforce CSRF checks independently of CORS.

If an API permits credentialed cross-origin fetches, CORS configuration must use an exact origin allowlist. The wildcard `*` is invalid for credentialed responses. Yet even a tight CORS configuration does not replace CSRF tokens for requests that can be sent via forms or navigations.

## 19. XSS and HttpOnly tokens

Placing a token in an `HttpOnly` cookie has an advantage over storing it in `localStorage`: scripts cannot read the cookie value directly via JavaScript. This makes it harder for an attacker to extract the token for use elsewhere.

Nevertheless, XSS can still:

- Send same-origin requests while the browser attaches cookies automatically.
- Read API responses that same-origin scripts are permitted to read.
- Alter user details, submit content, or execute transactions if no additional verification exists.
- Wait for the user to browse and act inside the compromised session.

Therefore, `HttpOnly` cookies mitigate credential theft, not XSS itself. Prevent XSS with output encoding, safe DOM APIs, CSP, Trusted Types, and dependency controls; simultaneously require re-authentication/step-up for high-risk actions.

## 20. Cookie tokens vs. Authorization bearer headers

These two credential transmission methods have different characteristics:

| Criterion | Token in cookie | `Authorization: Bearer` |
| --- | --- | --- |
| Who attaches credential | Browser automatically per cookie rules | Application/client sets header explicitly |
| CSRF | Has risk because cookies are sent automatically | Less prone to cookie-style automatic CSRF if the token is not auto-attached by the browser |
| XSS reading credential | `HttpOnly` blocks direct cookie reading | If token is in JS memory/storage, XSS can extract or use it |
| CORS | May require credentialed CORS cross-origin | CORS still applies; `Authorization` typically triggers preflight on cross-origin requests |
| Suitable for | Web apps/BFFs, session cookies | Native clients, service-to-service, or SPAs with an explicit token architecture |

No single choice fits every system. For same-origin web apps, BFF + `HttpOnly` session cookies generally reduce the need for JavaScript to manage tokens. For API clients requiring bearer tokens, token lifetimes, storage, and the XSS threat model must be managed carefully.

## 21. Access tokens and refresh tokens

If the architecture uses tokens, distinguish lifecycles:

- **Access token:** short-lived, used to call APIs with specific permissions and audience.
- **Refresh token:** longer-lived, used only to request new access tokens and requiring strict protection.

One design places the refresh token in an `HttpOnly` `Secure` cookie while keeping short-lived access tokens in BFF/client memory as dictated by the architecture. With a BFF, the browser can hold only a session cookie; the server-side BFF holds or manages tokens for downstream APIs.

Do not place long-lived refresh tokens in `localStorage` purely for convenience. If a refresh token is exposed, an attacker can sustain access much longer. The server needs rotation, reuse detection, revocation, and appropriate token binding to the client/session.

## 22. Refresh token rotation and reuse detection

With opaque refresh tokens or token families, a typical rotation flow:

1. The client sends the current refresh token to the refresh endpoint.
2. The server verifies the token is valid and has not already been used.
3. The server issues a new token and invalidates the old token in a single logical operation.
4. The server records the token family/session relationship.
5. If an old token is reused, the server treats it as possible token theft and revokes the family/session according to policy.

A refresh endpoint still receives cookies automatically, so it needs CSRF protection. Use POST, CSRF tokens or appropriate request verification, validate `Origin`/Fetch Metadata, and do not let the refresh endpoint become a CSRF primitive.

Rotation must handle concurrent requests and network retries. If the client sends two refresh requests simultaneously, the server must design concurrency/idempotency handling to avoid mistaking legitimate retries for reuse attacks or minting multiple uncontrolled token branches.

## 23. JWTs in cookies

If storing a JWT in a cookie, the server must validate:

- Signature with the right key and an algorithm in the allowlist.
- Issuer and audience matching the API receiving the token.
- `exp`, `nbf`, and time bounds.
- Appropriate token type/use, without confusing access tokens and ID tokens.
- Scopes/roles checked for the specific action.
- Key rotation and compromised key handling.
- Revocation or session version if invalidation before `exp` is needed.

Signed JWTs are not encrypted by default. An `HttpOnly` cookie protects against JavaScript reading, but does not replace JWT verification. Never trust claims merely because a token decodes cleanly; always verify the signature and claims server-side.

For applications requiring instant logout, session revocation, or rapid response when an account is locked, stateful server-side opaque session identifiers are generally easier to operate than long-lived stateless JWTs.

## 24. Expiration, logout, and revocation

Cookie expiration and token/session expiration are two separate layers:

- `Max-Age`/`Expires` controls how long the browser keeps the cookie.
- `exp` or expiry in the session store controls whether the server accepts the credential.
- Idle timeout limits periods of inactivity.
- Absolute lifetime caps total session duration.
- Revocation invalidates a session/token before natural expiration.

On logout:

1. The server invalidates the session or refresh token family.
2. The server returns `Set-Cookie` with the same name and `Max-Age=0` or a past `Expires`.
3. Cookie deletion must match the target scope, especially `Path` and `Domain`.
4. Clear related client-side data and caches containing account information.
5. Handle in-flight requests and concurrent token refreshes according to policy.

Example of deleting a host-only cookie:

~~~http
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
~~~

Simply deleting the cookie in the browser does not revoke a token copied beforehand. The server must invalidate the session/token for logout to be security-effective.

## 25. Fetch credentials and cookies

Fetch defaults to `same-origin` credentials. When calling an API on a different origin, the application may need `credentials: "include"`:

~~~js
const response = await fetch("https://api.example.net/profile", {
  method: "GET",
  credentials: "include"
});
~~~

The browser still enforces `SameSite`, `Secure`, domain/path, third-party cookie policies, and partitioning. `credentials: "include"` does not force the browser to send cookies blocked by `SameSite` or privacy policies.

If the frontend needs to read a credentialed cross-origin response, the API needs matching CORS headers:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Do not use `Access-Control-Allow-Origin: *` with credentialed requests. When possible, prefer a BFF or same-origin API to reduce cookie/CORS complexity and avoid sharing domain-wide cookies across subdomains.

## 26. Token cookies in iframes and third-party contexts

If an application is embedded in a cross-site iframe, cookies may be subject to `SameSite=None; Secure`, third-party cookie blocking, partitioning, or the Storage Access API. Merely setting `SameSite=None` does not guarantee cookies will always be sent.

For widgets requiring sessions inside an iframe:

- Clearly determine whether login inside a third-party context is genuinely necessary.
- Consider partitioned cookies (CHIPS) if the product model fits and browsers support it.
- If access to unpartitioned state is required, evaluate the Storage Access API and user interaction requirements.
- Never pass refresh tokens or long-lived access tokens via query strings or `postMessage`.
- Enforce CSRF checks on every endpoint that accepts cookies.
- Consider moving the login flow to top-level or using a BFF if feasible.

Partitioned cookies can give a widget separate state per top-level site, but they are not a global session-sharing solution and do not replace authorization. Test across your browser matrix, privacy settings, and login experience.

## 27. WebSockets and special requests

Cookies can be sent during the WebSocket handshake if cookie rules match. Therefore, WebSocket endpoints using session cookies still need `Origin` validation and connection authentication; do not assume WebSockets fall outside the CSRF threat model.

For other protocols or endpoints:

- Verify `Origin`/`Host` per design.
- Check user permissions before subscribing or sending data.
- Use short-lived tokens or one-time tickets when needed.
- Never put long-lived tokens in URLs because URLs can appear in logs and telemetry.
- Apply rate limits and connection controls.

## 28. Protecting responses and logs

Responses containing account data or session state should carry an appropriate cache policy, often:

~~~http
Cache-Control: no-store
~~~

Do not write `Cookie`, `Set-Cookie`, `Authorization`, or refresh token values to application logs, reverse proxy logs, analytics, or error tracking. If correlation is needed, use a hashed session identifier or a reference ID that cannot serve as a credential.

Limit cookie size; browsers and servers have implementation limits, typically around a few kilobytes per cookie. Do not store profiles, large payloads, or bloated JWTs inside cookies. Cookies are sent on many matching requests, increasing header overhead and risking proxy/server limits.

## 29. Testing and diagnostics

When testing tokens in cookies, record browser/version, scheme, top-level site, origin, frame tree, cookie attributes, and request method.

In DevTools:

1. Application/Storage → Cookies: inspect Name, Domain/Host, Path, Secure, HttpOnly, SameSite, Expires/Max-Age, and Partitioned if present.
2. Network → login response: verify whether `Set-Cookie` was accepted by the browser or flagged with warnings.
3. Network → API requests: check whether the cookie is sent in requests; never copy cookie values into tickets/logs.
4. Console: look for warnings regarding SameSite, third-party cookies, Secure contexts, or blocked cookies.
5. Verify the logout response deletes the right cookie scope and the server revokes the session.

Distinguish scenarios:

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Login succeeds but subsequent requests lack cookie | Domain/Path/Secure/SameSite or browser policy | Inspect cookie jar and request URL |
| Cookie appears in DevTools but JavaScript cannot read it | `HttpOnly` is active | Expected behavior for session cookies |
| Iframe does not receive cookie | `SameSite`, third-party blocking, or partitioning | Check top-level site, cookie attributes, and browser settings |
| Cross-origin API response unreadable | Misconfigured CORS or credentials setting | Check ACAO, ACAC, `Vary`, and fetch `credentials` |
| Request has cookie but returns 403 | CSRF token, `Origin`, or authorization failed | Check CSRF middleware and server-side permissions |
| Old token still works after logout | Server did not revoke or JWT still valid | Check session store, token family, and revocation |
| Subdomain receives cookie unexpectedly | Overly broad `Domain` attribute | Remove `Domain`, prefer host-only/`__Host-` |

## 30. Lab A — Observing HttpOnly

Use only lab applications and dummy sessions.

1. Log in so the server sets a cookie with `Secure`, `HttpOnly`, `SameSite=Lax`.
2. Open DevTools → Application → Cookies to inspect attributes.
3. In the Console of the exact origin, run `document.cookie`.
4. Send a same-origin request to a lab endpoint requiring authentication.

**Expected:** The `HttpOnly` cookie does not appear in `document.cookie`, yet the browser sends the cookie in matching requests. This demonstrates that `HttpOnly` blocks direct reading rather than blocking session usage.

## 31. Lab B — Testing SameSite and CSRF

Create two lab sites: `app.lab.example` and `attacker.lab.other`. On `app`, create a POST endpoint that modifies a dummy value. Use a form on the attacker site to send a request to `app`.

Test cookies in turn with `SameSite=Strict`, `Lax`, and `None; Secure`. Observe cookies in Network requests and server results.

**Expected:** Cookie attachment behavior varies with `SameSite` and request type. When the endpoint enforces CSRF tokens/`Origin` validation, requests lacking valid proof must be rejected even if the cookie is sent.

## 32. Lab C — CSRF tokens

1. Create a lab session and a session-bound CSRF token.
2. Render a form with a hidden token or retrieve the token from a same-origin endpoint.
3. Send a valid POST with the token.
4. Resend the POST without a token and with an invalid token.
5. Attempt submitting the form from a second lab origin.

**Expected:** Valid requests are accepted; requests missing/invalidating the token are rejected. Do not log real session cookies or tokens.

## 33. Lab D — Cookie scope and prefixes

Test setting a host-only cookie, a cookie with `Domain=.example.test`, and a `__Host-session` cookie across lab hosts. Compare requests to `app.example.test` and `sub.example.test`; test invalid `__Host-` configurations by adding `Domain` or omitting `Path=/`.

**Expected:** Host-only cookies are not shared with subdomains; `Domain` cookies have wider scope; browsers reject `__Host-` cookies that violate prefix rules. Cookies are not partitioned by port.

## 34. Lab E — Fetch credentials and CORS

Run frontend and API on two lab origins. Test default `fetch` and then `fetch` with `credentials: "include"`. Configure the API with an explicit ACAO origin, ACAC `true`, and `Vary: Origin`; then test wildcard.

**Expected:** Cross-origin cookies are sent only if cookie rules permit and the request enables appropriate `credentials`. Credentialed responses must not use ACAO wildcard. A CORS failure does not prove the request was not sent; check Network and server logs.

## 35. Lab F — Logout and token revocation

Create a stateful server-side opaque lab session. Log in, confirm requests are authenticated, then call logout so the server revokes the session and deletes the cookie. Try replaying the old cookie from a test client.

**Expected:** The cookie is deleted in the browser and the old session is rejected by the server. Clearing cookies solely on the client without revoking the session fails to invalidate copied credentials.

## 36. Common design mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Storing token cookies without `Secure` | Can be sent over HTTP unintentionally | Enable `Secure` and deploy HTTPS |
| Omitting `HttpOnly` on session cookies | XSS can directly read the token | Set `HttpOnly`; mitigate XSS independently |
| Thinking `HttpOnly` stops XSS from acting | Scripts can still send requests with cookies | Prevent XSS and protect sensitive actions |
| Using `SameSite=None` without `Secure` | Cookie violates modern browser requirements | Add `Secure` and assess third-party policies |
| Relying solely on `SameSite` against CSRF | Same-site cross-origin and certain navigations can still carry cookies | Combine CSRF tokens, `Origin`, and Fetch Metadata |
| Using GET to modify data | Navigations/links can trigger actions | Use state-changing methods and CSRF validation |
| Setting overly broad `Domain` | Cookie is shared across multiple subdomains | Prefer host-only and `__Host-` |
| Using `Path` as a security boundary | `Path` does not isolate same-host applications | Use separate hosts/origins when a boundary is needed |
| Not rotating session after login | Increases session fixation risk | Generate a new session identifier after authentication |
| Only deleting cookie on logout | Copied tokens can still be used | Revoke session/tokens server-side |
| Long-lived JWTs without revocation | Tokens remain valid after logout/account lock | Use short expiry, version/denylist, or opaque sessions |
| Using CORS instead of CSRF tokens | Form requests can still send cookies | Design dedicated CSRF protection |
| Logging `Cookie`/`Set-Cookie` | Exposes credentials in observability systems | Redact and use safe correlation IDs |
| Sending tokens in URLs | Tokens can leak via history/logs/referrer | Use cookies/headers per architecture |

## 37. Review checklist for tokens in cookies

- [ ] Explicitly chose session identifier, opaque token, or JWT with justification.
- [ ] Authentication cookies have `Secure` and `HttpOnly`.
- [ ] `SameSite` is explicitly declared according to business flows.
- [ ] Prefer host-only; consider `__Host-` with `Path=/` and no `Domain`.
- [ ] `Path` is not used as a security boundary.
- [ ] Session identifiers have high entropy and are rotated after login/privilege change.
- [ ] Server enforces expiry, idle timeout, absolute lifetime, and revocation.
- [ ] State-changing endpoints never use GET.
- [ ] CSRF token or equivalent anti-CSRF mechanism is present.
- [ ] `Origin`/`Referer` validation and Fetch Metadata are considered.
- [ ] `SameSite` is treated as defense in depth, not the sole layer.
- [ ] `HttpOnly` is not mistaken for protection against all XSS impact.
- [ ] JWTs are verified for signature, issuer, audience, expiry, and algorithm allowlist.
- [ ] Refresh tokens have rotation, reuse detection, and revocation.
- [ ] Fetch `credentials`/CORS are configured properly if APIs are cross-origin.
- [ ] Third-party cookie blocking/partitioning is tested if iframes are involved.
- [ ] Logout revokes the session server-side and deletes cookies with matching scope.
- [ ] Cookies, tokens, and `Authorization` headers are redacted from logs.
- [ ] Browser tests cover cookie acceptance, request attachment, and CSRF failures.

## 38. Self-check questions

1. How do tokens in cookies differ from tokens in `localStorage` in how the browser sends credentials?
2. Why does `HttpOnly` reduce token theft yet not stop XSS from sending requests?
3. What distinct problems do `Secure`, `HttpOnly`, and `SameSite` solve?
4. Is `SameSite` based on site or origin? How does this affect subdomains?
5. Why does automatic cookie transmission give rise to CSRF?
6. How do synchronizer tokens differ from double-submit cookies?
7. Why does CORS not replace CSRF protection?
8. What attributes does `__Host-` require?
9. How do opaque session identifiers differ from JWTs in terms of revocation and server state?
10. What risks do refresh token rotation and reuse detection help reduce?
11. Why is deleting a cookie in the browser insufficient to revoke a copied token?
12. What should be checked when a token cookie is not sent inside a cross-site iframe?

## 39. Key takeaways

Tokens in cookies leverage automatic browser credential transmission and attributes like `Secure`, `HttpOnly`, and `SameSite`. For web sessions, a host-only cookie with `Secure`, `HttpOnly`, appropriate `SameSite`, and the `__Host-` prefix is a strong starting point. `HttpOnly` reduces the ability of XSS to read/extract tokens, yet malicious same-origin scripts can still perform requests under the current session.

Because cookies travel automatically with requests, protect state-changing endpoints with CSRF tokens, `Origin`/Fetch Metadata checks, and never use GET for side effects. Manage tokens server-side with expiry, rotation, revocation, and logout; test CORS, `SameSite`, and third-party cookie behavior in target browsers. **Cookies protect how credentials are stored and transported; CSRF protection verifies request intent; XSS defenses protect the code running in the origin.**
