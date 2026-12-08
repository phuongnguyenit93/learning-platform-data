# Authentication session cookies: designing and protecting sessions in the browser

## 1. What is an authentication session cookie?

An **authentication session cookie** is a cookie the browser stores holding an identifier or credential representing a logged-in session. When a user logs in successfully, the server creates a session and sends a cookie via an HTTP response. The browser stores the cookie according to its declared attributes, then automatically attaches it to requests matching the domain, path, scheme, lifetime, and cookie policy.

A typical example:

~~~http
Set-Cookie: __Host-session=RANDOM_OPAQUE_ID; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The cookie value should be a random, unpredictable session identifier and should not contain passwords, personal information, or permissions encoded in a way that can be decoded on the client. The server uses that identifier to look up the session and verify login status, user, lifetime, and current permissions.

A session cookie is a **bearer credential**: anyone possessing a valid value may be able to use the corresponding session. Therefore, protecting cookies must include TLS, proper cookie attributes, XSS/CSRF defenses, session lifecycle management, server-side revocation, and avoiding leaks via logs or URLs.

This lesson belongs to the **Authentication browser** chapter of module **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**. The module analyzes security boundaries between the browser, origin, cookies, and web applications; studies Same-Origin Policy, CORS, XSS, CSRF, clickjacking, CSP, Trusted Types, and security headers. This lesson focuses on cookies used for authentication sessions: how servers issue them, how browsers store/send them, protective attributes, preventing session fixation, handling CSRF, expiration, logout, and verifying actual behavior.

### Learning Objectives

After this lesson, learners will be able to:

1. Describe the session cookie lifecycle from login to logout.
2. Distinguish cookies from session state stored on the server.
3. Set `Set-Cookie` with appropriate `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain`.
4. Explain host-only cookies, domain cookies, and the limits of `Path`.
5. Use `__Host-` and `__Secure-` prefixes to enforce certain configuration conditions.
6. Distinguish cookie expiration from server-side session expiration.
7. Prevent session fixation by rotating session IDs after authentication and privilege changes.
8. Design idle timeouts, absolute timeouts, and session revocation.
9. Understand how SameSite, CORS, and CSRF solve different problems.
10. Delete cookies with the correct scope and revoke server-side sessions on logout.
11. Evaluate third-party cookie restrictions and cookie partitioning.
12. Inspect cookies/sessions safely using DevTools and HTTP logs.

## 2. Cookies and server sessions are two different components

A cookie is data the browser stores and sends in requests. A session is the authentication/session state managed by the server. The two components typically work together as follows:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as Authentication server
    participant S as Session store
    B->>A: POST /login (credentials)
    A->>A: Verify credentials and login policy
    A->>S: Create session with random ID
    S-->>A: Session stored
    A-->>B: Set-Cookie: session=opaque-id
    B->>A: GET /account (Cookie automatically sent)
    A->>S: Look up and verify session
    S-->>A: User, status, permissions, expiry
    A-->>B: Response per current permissions
~~~

The cookie typically contains only the session ID. The server stores information such as user ID, login timestamp, last-active timestamp, MFA status, permissions, or required metadata in the session store.

### 2.1. Why not store the entire session in the cookie?

Cookies have size limits and are sent on matching requests. Putting profiles, roles, permission lists, or large data inside cookies increases request sizes and easily causes bugs when data changes.

Cookies can also be inspected by users through browser tools. If using signed stateless cookies, the server still must verify validity, expiry, audience, and revocation capability; never trust a payload merely because the client sent it back.

### 2.2. Session ID is a bearer credential

If an attacker obtains a valid session ID, they can impersonate the user until the session expires or is revoked, depending on the architecture. Therefore:

- Generate session IDs using a cryptographic random number generator.
- Use sufficiently large entropy and non-sequential values.
- Do not simply encode a user ID and use it as a session ID.
- Do not write intact session IDs into logs.
- Transmit only over HTTPS.
- Revoke sessions on logout, account lockout, or risk detection.

### 2.3. Session store

The server can store sessions in a database, Redis, or another session management system. The choice depends on load, lifetime, availability, and revocation requirements.

The session store must have an appropriate TTL policy, backup/replication, and restricted access controls. Never let the client decide whether a session is still valid based solely on a timestamp or role inside a cookie.

## 3. Authentication session cookie lifecycle

A typical lifecycle includes:

1. The user submits login credentials over HTTPS.
2. The server verifies password/passkey/MFA and account status.
3. The server destroys or invalidates any pre-authentication session ID if present.
4. The server generates a new session ID and stores the session.
5. The server sends `Set-Cookie` with protective attributes.
6. The browser stores the cookie and automatically sends it on matching requests.
7. The server checks the session and authorization for each request.
8. The session expires, is revoked, or the user logs out.
9. The server invalidates the session; the response expires the cookie on the browser side.

Do not treat the browser still holding a cookie as proof that the server-side session is still valid. A cookie can persist after a session has been revoked or expired.

## 4. Set-Cookie: server issues cookies

The server creates cookies using the `Set-Cookie` response header:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=opaque-random-value; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
~~~

Each cookie should be issued with a separate `Set-Cookie` header. Do not concatenate multiple cookies into one comma-separated header, because `Expires` can contain commas and parsing will break.

Browser JavaScript cannot directly set the `Set-Cookie` header in a response. Cookies are processed by the browser according to the response and its cookie policy.

### 4.1. Set-Cookie is unreadable via Fetch

`Set-Cookie` is a forbidden response-header name. JavaScript cannot read it via:

~~~js
const response = await fetch("/login");
console.log(response.headers.get("Set-Cookie")); // null
~~~

The browser can process `Set-Cookie` even though scripts cannot read the header. For cross-origin Fetch, receiving and storing cookies also depends on credentials mode, CORS credentials policy, and cookie privacy policies.

### 4.2. The browser sends Cookies automatically

When a cookie matches a request, the browser constructs the request header:

~~~http
Cookie: __Host-session=opaque-random-value
~~~

A page cannot manually set the `Cookie` request header using Fetch or XMLHttpRequest in the browser. Cookies are selected from the cookie store according to browser rules.

### 4.3. Cookies are not arbitrary application data

Cookies have browser-specific limits on size, count, and eviction policies. Do not use cookies as a database or a place to store large payloads. Keep only the session identifier and small, non-sensitive preferences when truly necessary.

## 5. Secure: send cookies only over secure connections

The `Secure` attribute requires the browser to send the cookie only over secure transport per cookie rules:

~~~http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

In production, authentication session cookies need `Secure`. Combine with HTTPS and valid TLS configurations to protect requests/responses in transit.

### 5.1. Secure does not replace TLS configuration

`Secure` does not create certificates, fix mismatched hostnames, or automatically encrypt HTTP endpoints. The server still needs HTTPS, valid certificates, safe redirects, and appropriate HSTS.

### 5.2. Do not fall back to HTTP

If an HTTPS endpoint has a certificate or proxy error, do not switch session cookies to HTTP just "so login keeps working". Fix TLS, DNS, proxy, or the endpoint. Downgrading transport can expose bearer credentials.

### 5.3. Local development

Browsers have special rules for localhost/loopback and secure contexts in development environments. Do not carry local exceptions into production configuration. Prefer using local HTTPS with a controlled trusted dev certificate to thoroughly test the `Secure` attribute.

## 6. HttpOnly: restricting JavaScript from reading session cookies

`HttpOnly` prevents JavaScript from accessing the cookie via `document.cookie`:

~~~http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

If a cookie lacks `HttpOnly`, same-origin scripts can read it via `document.cookie` provided the cookie matches the URL and has no other restrictions.

`HttpOnly` is very important for session cookies because it reduces the ability of XSS to directly steal the session ID value.

### 6.1. HttpOnly does not stop all XSS actions

If XSS executes in the origin, malicious scripts can still send requests to the API. The browser may automatically attach matching `HttpOnly` cookies, and the script can read responses the current user is permitted to read.

Therefore, `HttpOnly` reduces direct cookie theft risk but does not replace:
- Output encoding and safe DOM APIs.
- CSP and Trusted Types where appropriate.
- Server-side authorization.
- CSRF defenses.
- Limiting session permissions and lifetimes.

### 6.2. JavaScript cannot delete HttpOnly cookies

`document.cookie` cannot read or delete `HttpOnly` cookies. The server needs to send an expired `Set-Cookie` matching the name and scope. The user's browser settings/DevTools can still manage cookies.

Do not use `HttpOnly` as a guarantee that cookies are hidden from the person controlling the browser.

## 7. SameSite: controlling cookie sending in cross-site contexts

`SameSite` controls whether the browser sends cookies in certain cross-site request contexts. Main values:

| Value | General behavior |
| --- | --- |
| `Strict` | Sent only in same-site contexts per browser rules; may not be sent when a user arrives on the site via an external link. |
| `Lax` | Allows cookies in same-site contexts and certain safe top-level cross-site navigations per browser rules. |
| `None` | Allows cookies in cross-site contexts if browser conditions are met; modern browsers require `Secure`. |

Example:

~~~http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

`Lax` is usually a suitable starting point for typical web application session cookies. Choose `Strict` if UX and login flows allow it; use `None` only when cross-site cookies are genuinely needed and proper CSRF defenses are in place.

### 7.1. Same-site differs from same-origin

An origin consists of scheme, host, and port. A site is a concept based on scheme and registrable domain per cookie/browser rules. Two subdomains can be different origins yet still be same-site.

Example:
- `https://app.example.test`
- `https://auth.example.test`

The two URLs are different origins because their hosts differ, yet they may be considered same-site under schemeful site rules. Therefore `SameSite` does not replace an `Origin` allowlist when protecting sensitive endpoints.

### 7.2. SameSite=None requires Secure

Cross-site cookies typically require:

~~~http
Set-Cookie: federated-session=value; Path=/; Secure; HttpOnly; SameSite=None
~~~

Browsers may block third-party cookies or apply other privacy policies even if a cookie has `SameSite=None; Secure`. Do not assume this configuration guarantees cookies will always be sent in iframes or third-party contexts.

### 7.3. Default SameSite

If `SameSite` is omitted, modern browsers typically apply a default behavior equivalent to `Lax` per their policies; certain compatibility details may vary. For session cookies, explicitly declare the attribute rather than relying on an implicit default.

## 8. Domain: host-only cookies and domain cookies

If `Set-Cookie` omits `Domain`, the cookie is host-only and is only sent to the host that set it:

~~~http
Set-Cookie: session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

If the response came from `app.example.test`, a host-only cookie applies only to that host.

If `Domain` is declared:

~~~http
Set-Cookie: session=opaque-id; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

the cookie may be sent to that domain and matching subdomains. This expands the trust scope across multiple hosts.

### 8.1. Prefer host-only for sessions

If session sharing across subdomains is not needed, omit `Domain`. Host-only cookies reduce the number of hosts that can receive credentials.

A compromised or misconfigured subdomain can increase risk when cookies are shared on the parent domain. Do not use a broad `Domain` merely for convenient login across multiple apps.

### 8.2. A leading dot in Domain makes no difference

In modern cookie handling, `Domain=example.test` and `Domain=.example.test` are treated as equivalent; a leading dot does not create a separate security scope.

### 8.3. Cookies cannot be set for public suffixes

Browsers reject `Domain` values belonging to public suffixes, such as shared suffixes on the Public Suffix List. Servers cannot create overly broad cookies for a public suffix to share credentials across unrelated sites.

## 9. Path: cookie routing, not a security boundary

`Path` restricts the URL paths to which the browser sends a cookie:

~~~http
Set-Cookie: admin-session=value; Path=/admin; Secure; HttpOnly; SameSite=Lax
~~~

The cookie above is sent for request paths matching `/admin` per path-matching rules.

However, `Path` is not a security isolation mechanism between applications on the same host. Same-origin scripts may be able to access non-HttpOnly cookies per `document.cookie` rules; applications on the same origin also share many origin privileges.

Do not rely on `Path` to protect an admin session from an untrusted application running on the same origin. Use separate origins/subdomains and server-side authorization.

### 9.1. Deleting a cookie must match the exact Path

If a cookie was created with `Path=/admin`, deleting the cookie with `Path=/` can create another cookie with the same name instead of deleting the old one. Deletion responses must match the `Domain`/host-only scope and `Path` of the cookie being removed.

## 10. __Host- and __Secure- prefixes

Modern browsers support cookie name prefixes to enforce certain conditions when accepting cookies.

### 10.1. __Host-

A cookie starting with `__Host-` must meet these key conditions:
- Set from a secure origin per prefix requirements.
- Have the `Secure` attribute.
- Have `Path=/`.
- Have no `Domain` attribute.

Example:

~~~http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

This prefix ensures the cookie is host-only, cannot be set with the same name for the parent domain by a subdomain, and applies across the entire host.

### 10.2. __Secure-

A cookie starting with `__Secure-` must be set in a secure context and have the `Secure` attribute per browser rules:

~~~http
Set-Cookie: __Secure-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

`__Secure-` does not mandate `Path=/` or forbid `Domain` like `__Host-`. If architecturally suitable, `__Host-` typically enforces tighter scope constraints for session cookies.

### 10.3. Prefixes do not replace server checks

Prefixes are enforced by supporting browsers when processing cookies. The server still needs to verify sessions, permissions, CSRF, and TLS configuration. For legacy browsers or non-browser clients, do not treat prefixes as an authorization mechanism.

## 11. Cookie lifetime and session lifetime

Cookies have two common lifetime mechanisms:

- Session cookie: omits `Expires` or `Max-Age`; the browser retains it for the browser session lifecycle.
- Persistent cookie: includes `Expires` or `Max-Age`; the browser may store it across browser restarts until it expires or is deleted.

Example persistent cookie:

~~~http
Set-Cookie: remember-device=value; Max-Age=2592000; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

`Max-Age` is measured in seconds; if both `Expires` and `Max-Age` are present, `Max-Age` generally takes precedence under cookie rules.

### 11.1. A session cookie does not mean the server session lives until browser close

The server can enforce a shorter TTL. A session can expire due to idle timeout, absolute timeout, revocation, or security policy even while the browser still holds the cookie.

Conversely, session cookies may be restored by the browser via session restore depending on the browser. Do not rely on closing a window to revoke a server-side session.

### 11.2. Cookie expiry does not replace server expiry

If a cookie has a 30-day `Max-Age` but the server session expires after 20 minutes of inactivity, requests after 20 minutes must be rejected by the server. Never let the client decide whether a session is alive based solely on cookie expiry.

### 11.3. Remember me is a separate design

"Remember me" typically requires a separate long-lived credential or refresh mechanism with rotation, revocation, and reuse detection. Do not simply set the primary session cookie to live for one year.

Separate short-lived sessions from persistent login tokens if the architecture requires it. Long-lived tokens must have appropriate scope, rotation, storage, and revocation strategies.

## 12. Generating secure session IDs

Session IDs need to be generated by a server-side cryptographically secure random generator. Do not use:
- Timestamps or incrementing numbers.
- User IDs or emails.
- Predictable password hashes.
- Non-cryptographic random generators.
- Static values shared across all users.

A Node.js example generating a random token:

~~~js
import { randomBytes } from "node:crypto";

const sessionId = randomBytes(32).toString("base64url");
~~~

32 random bytes provide high entropy for a session identifier. The server stores a hash or the identifier value per the session store design; if storing a hash, corresponding lookup and rotation procedures are required.

Do not log `sessionId`. If correlation is needed, generate a separate request ID that grants no session access.

## 13. Session fixation and rotation

**Session fixation** occurs when an attacker forces a victim to use a session ID already known or controlled by the attacker, and waits for the victim to log in so that session becomes authenticated.

The core defense is rotating the session ID after successful authentication.

Safe flow:
1. The browser may have an anonymous session prior to login.
2. The user submits authentication credentials.
3. The server verifies password/MFA/passkey.
4. The server invalidates the old anonymous/pre-auth session ID if applicable.
5. The server creates a new random session ID.
6. The server binds the authenticated state to the new session.
7. The server sends `Set-Cookie` containing the new ID.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant S as Server
    B->>S: Request with anonymous session A
    S->>S: Authenticate credentials
    S->>S: Revoke session A
    S->>S: Create authenticated session B
    S-->>B: Set-Cookie session=B
    B->>S: Subsequent request with session B
~~~

### 13.1. Rotate sessions after privilege changes

Consider rotating sessions when:
- Login succeeds.
- MFA completes or assurance level increases.
- Transitioning from anonymous to authenticated.
- Significant privilege changes or tenant switching occur.
- Performing sensitive operations requiring re-authentication.

Do not rotate arbitrarily on every request if doing so breaks concurrent requests; design controlled grace/transition handling and revoke the old session promptly.

### 13.2. Do not keep the old session ID after login

If the server simply adds an `authenticated` flag to the old session ID, an attacker knowing the prior ID can hijack the session after the user logs in. Create a new ID and invalidate the old ID.

## 14. Idle timeout and absolute timeout

Sessions need server-side lifetimes. Two common limits:

| Timeout | Meaning |
| --- | --- |
| Idle timeout | The session expires after a period without valid activity. |
| Absolute timeout | The session expires after a maximum total time since creation or authentication, even if activity continues. |

Illustrative policy example:
- Idle timeout: 20 minutes for sensitive applications.
- Absolute timeout: 8 hours.
- Re-authentication: require re-verification before high-risk actions.

Specific numbers must be based on threat model, UX, compliance, and data types; no single value fits every application.

### 14.1. Which activities reset the idle timeout?

The server needs to define which requests count as valid activity. Do not let endless background polling keep a session alive forever when the user is not interacting.

Do not update last-activity before authenticating a request or when a request is invalid. An attacker should not be able to extend a session using unauthorized requests.

### 14.2. Absolute timeout cannot be extended by activity

An absolute timeout limits the total duration of a session. If every request resets the absolute expiry, it becomes a second idle timeout and loses its goal of limiting long-lived sessions.

When the absolute timeout expires, require a fresh login or re-authentication per policy.

## 15. Server-side session revocation

Sessions must have a revoked/expired state. Events that may require revocation:
- User logs out.
- User changes password or resets credentials.
- Admin locks the account.
- Compromised credentials or suspicious behavior detected.
- MFA is reset.
- User selects "log out from all devices".
- Policy requires revocation when permissions or tenant change.

If the server uses a session store, delete or mark the session as revoked. If using stateless tokens, a revocation strategy such as a denylist, version counter, key rotation, or short token lifetime is needed depending on architecture.

### 15.1. Single-device logout and all-device logout

Regular logout typically revokes the current session. "Logout all devices" needs to locate and revoke every session/refresh token belonging to the user, which can rely on a session registry or token version.

Do not assume deleting cookies on one browser revokes cookies on other devices.

### 15.2. Session rotation and concurrent requests

When rotating a session, multiple concurrent requests may still carry the old ID. The server needs to handle the transition consistently, without keeping the old ID valid for too long or allowing it to continue performing sensitive operations.

Design a grace window if genuinely required, restrict its scope and duration, and ensure the old session cannot be used to log in again or elevate privileges.

## 16. Proper logout

Logout needs to be a state-changing action and should generally use POST with appropriate CSRF protection:

~~~http
POST /logout HTTP/1.1
Cookie: __Host-session=opaque-id
Origin: https://app.example.test
X-CSRF-Token: csrf-token-value
~~~

Server:
1. Validate session and CSRF.
2. Revoke the session on the server side.
3. Expire the cookie via `Set-Cookie` with matching name/scope.
4. Clear sensitive client data per policy.
5. Return a clear logout result.

Example response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json
~~~

### 16.1. Deleting cookies does not replace revocation

If you only expire the cookie while the server still accepts the old session ID, a stolen copy of the credential can still be used. Server-side revocation is a mandatory step.

### 16.2. Delete with the exact Domain and Path

A cookie is identified by its name together with its Domain/host-only scope and Path. The deletion response must match the original cookie's scope. A host-only cookie using `__Host-` has no `Domain` and has `Path=/`, simplifying the deletion process.

If cookies with the same name exist across multiple Paths or Domains, multiple `Set-Cookie` headers may be needed to delete each issued cookie. Avoid unnecessarily creating cookies with the same name under different scopes.

### 16.3. Logout should not use GET

GET is designed for safe operations according to HTTP semantics. Using GET for logout can be triggered by links, crawlers, prefetching, or CSRF. Use POST and enforce CSRF/Origin checks per architecture.

## 17. CSRF and session cookies

Cookies are automatically sent by the browser on matching requests. This provides convenience for sessions, but is also the basis of Cross-Site Request Forgery (CSRF): another page can cause the browser to send a request to an application where the user is logged in.

For instance, a user is logged into `app.example.test` and then visits a malicious page. The malicious page can attempt to submit a form or navigate to a state-changing endpoint. If the cookie is sent and the server does not verify the request, the action can occur even though the attacker cannot read the response.

### 17.1. SameSite is a defense layer, not the entirety of CSRF defense

`SameSite` Lax/Strict reduces cookies being sent in certain cross-site contexts. However:
- Same-site yet different origins can still be same-site.
- SSO/callback flows may need special handling.
- Browser policies can differ.
- Same-site requests from a compromised subdomain remain a concern.

For sensitive actions, combine CSRF tokens, Origin validation, or Fetch Metadata according to the threat model.

### 17.2. CSRF tokens

The server can issue a CSRF token bound to the session and require the client to send it back in a header or form body for state-changing requests. The token must be verified server-side and never accepted merely because the client sent any value.

With `HttpOnly` cookies, the frontend does not need to read the session cookie to send the CSRF token; the token can be supplied via a response body or another secure mechanism bound to the session.

### 17.3. Origin and Referer validation

The server can inspect `Origin` on state-changing requests, using `Referer` as a fallback per an appropriate policy. Compare exact origins, do not use substring matching.

Do not arbitrarily accept a missing `Origin` on sensitive browser-only endpoints. For native clients or special flows, design separate authentication mechanisms.

### 17.4. CORS does not replace CSRF defense

CORS primarily determines whether cross-origin JavaScript is allowed to read the response. Simple requests can be sent without preflight. Therefore, a server cannot just enable a CORS allowlist and assume cookie-authenticated endpoints are protected against CSRF.

## 18. CORS and Fetch credentials

If the frontend and API are on different origins, Fetch defaults to `credentials: "same-origin"`. To send cookies cross-origin, configure:

~~~js
const response = await fetch("https://api.example.test/account", {
  credentials: "include"
});
~~~

The server must return a specific origin and allow credentials:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Do not use `Access-Control-Allow-Origin: *` when the response involves credentials. Cookies remain subject to `SameSite`, `Secure`, `Domain`, `Path`, third-party cookie restrictions, and partitioning.

### 18.1. Cross-origin Set-Cookie

The browser can process `Set-Cookie` in a cross-origin response if credentials mode and related policies allow it. JavaScript still cannot read the `Set-Cookie` header.

If cookies are blocked by third-party cookie policy, adding `Access-Control-Allow-Credentials` does not force the browser to store/send cookies.

### 18.2. CORS is not session sharing

Allowing CORS from an origin does not automatically share cookies. Cookie Domain/host scope and credentials mode decide whether cookies are sent; CORS decides whether scripts can read the response per policy.

## 19. Third-party cookies and partitioning

Browsers increasingly restrict cookies in third-party contexts to reduce tracking. A cookie used in an iframe or cross-site request may be blocked even if the server sets `SameSite=None; Secure`.

If the product needs embedded login or cross-site integration:
- Prefer top-level redirect flows when suitable.
- Avoid relying on unstable third-party cookies.
- Test against actual browser privacy settings.
- Consider the Storage Access API when the use case and browser support it.
- Evaluate CHIPS/Partitioned cookies if separate state per top-level site is required.

### 19.1. Partitioned cookies (CHIPS)

Cookies with the `Partitioned` attribute can be stored in a partition bound to the top-level site on supporting browsers. Illustrative example:

~~~http
Set-Cookie: widget-session=value; Path=/; Secure; HttpOnly; SameSite=None; Partitioned
~~~

A partitioned cookie is not a globally shared cookie across all websites. The same embedded origin can have separate cookie states when embedded under different top-level sites.

Check browser support and related attribute requirements. Do not use `Partitioned` as a replacement for authentication or authorization.

### 19.2. Storage partitioning is not complete session isolation

Partitioning changes how browsers partition certain states by top-level site. The server must still verify sessions and permissions; do not infer that partitioned cookies automatically solve all CSRF or tracking issues.

## 20. Cookie prefixes and preventing cookie tossing

An untrusted subdomain might try to set a cookie with the same name for the parent `Domain` if cookie policy allows it. This can cause duplicate cookie names or cookie tossing in applications that parse headers carelessly.

Mitigations:
- Prefer host-only cookies.
- Use the `__Host-` prefix for session cookies when appropriate.
- Avoid broad `Domain` attributes unless needed.
- Have the server handle duplicate cookie names deterministically and reject ambiguous states if necessary.
- Do not select a session simply by taking the first/last value without a clear policy.

The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` in supporting browsers, reducing the ability of subdomains to set a same-named cookie for a parent scope.

## 21. Session cookies and XSS

XSS can execute JavaScript in the application's origin. If the session cookie lacks `HttpOnly`, scripts can read its value via `document.cookie` within allowed scope.

When a cookie has `HttpOnly`:
- Scripts cannot directly read the session ID.
- The browser still automatically attaches the cookie on matching Fetch/navigation/WebSocket requests.
- Malicious scripts can perform actions within the user's permissions if the server lacks additional controls.
- Responses the user is allowed to read can still be exfiltrated.

Defenses:
- `HttpOnly` for session cookies.
- Appropriate `Secure` and `SameSite`.
- CSP, Trusted Types, and safe DOM APIs.
- Output encoding and third-party script control.
- Server-side authorization and business logic checks.
- Re-authentication for high-risk actions.
- Limiting session lifetimes and revoking sessions.

Do not use CSRF tokens as a cure for XSS. XSS can often read CSRF tokens from the DOM or call APIs within the current session depending on the design.

## 22. Session cookies and HTTPS/TLS

Session cookies are bearer credentials and therefore require protection in transit. Use HTTPS across the entire login flow and application, not just the login endpoint.

Measures:
- Redirect HTTP to HTTPS before issuing sessions.
- Set `Secure` on cookies.
- Use HSTS appropriate for the domain/subdomains after rollout evaluation.
- Eliminate mixed content in API calls.
- Verify TLS certificates and hostnames.
- Do not let reverse proxies downgrade requests to the client.
- Trust forwarded scheme headers only from explicitly trusted proxies.

### 22.1. TLS termination at a reverse proxy

If TLS terminates at a load balancer, the proxy may forward internal requests to the backend. The backend must know the original public request was HTTPS via trusted proxy configuration.

Never trust `X-Forwarded-Proto` sent directly by arbitrary clients. If the backend thinks the request is HTTP, it may produce incorrect redirects or `Set-Cookie` headers. Explicitly configure trusted proxies and verify actual responses.

### 22.2. HSTS and Secure cookies

`Secure` cookies require the browser to send them over secure transport. HSTS helps the browser remember that the host must be accessed over HTTPS. The two mechanisms complement each other but do not replace one another.

HSTS does not fix broken certificates and `Secure` cookies do not automatically enable HSTS.

## 23. Session cookies and caching

Authentication cookies do not automatically stop browsers or proxies from caching responses containing private data. APIs and sensitive pages need appropriate cache policies.

Example:

~~~http
Cache-Control: no-store
~~~

This can be used for responses containing sensitive data that should not be stored in HTTP caches. Do not confuse `no-cache` with `no-store`: `no-cache` requires revalidation before reuse; `no-store` forbids storing per HTTP caching rules.

Cache Storage managed by the application/service worker is a separate mechanism. Do not cache personal responses in Cache Storage unless there is an offline requirement, per-user namespacing, and explicit cleanup.

## 24. Handling expired sessions

When the server receives a cookie whose session is expired or revoked, return an appropriate authentication result, typically `401` for APIs. Do not rely solely on cookie expiry to decide.

The frontend should:
- Clear sensitive UI state.
- Stop polling/WebSockets.
- Transition to the login flow or display session expired.
- Preserve unsent drafts if possible and safe.
- Avoid infinitely retrying `401` requests.
- Avoid logging cookies/session IDs.

The server may send an expired `Set-Cookie` when detecting an invalid session, while ensuring the scope matches the originally issued cookie.

## 25. Multi-tab and multiple sessions

Multiple tabs in the same origin typically share the browser profile's cookie store. When one tab logs out or the server revokes the session, other tabs may continue displaying stale data until the next request detects the invalid session.

Design:
- Backend verifies the session on every request.
- `BroadcastChannel` or an equivalent mechanism can notify other tabs of logout to update UI.
- Never use cross-tab messages as proof of authorization.
- Stop WebSockets and background activity when the session is revoked.
- Handle in-flight requests during logout.
- Do not retain sensitive data in UI state longer than needed.

`BroadcastChannel` is a client-side synchronization signal; the server remains the source of truth for sessions.

## 26. Device-based sessions and session management

Applications can provide a "Logged-in devices" page showing:
- General device/browser name.
- Last login timestamp.
- Last activity timestamp.
- Approximate location if justified and the user is informed.
- Whether it is the current session or another session.
- A revoke session action.

Do not collect excessive fingerprinting just to identify devices. If providing "logout all devices", the server must revoke associated sessions/tokens and notify open real-time connections.

## 27. Debugging session cookies with DevTools

In Chrome/Chromium, cookies can be inspected under DevTools → Application → Storage → Cookies. Tab/menu names vary by browser/version.

Check:
1. Cookie name and domain/host-only status.
2. Path.
3. Expires/Max-Age.
4. Secure.
5. HttpOnly.
6. SameSite.
7. Partitioned if supported by the browser.
8. Whether the cookie was blocked/rejected due to policy.
9. Which requests actually sent the cookie under Network → Cookies/Request Headers.
10. Whether `Set-Cookie` responses show warnings or blocked reasons.

Do not copy session cookie values into tickets, screenshots, chats, or logs. Record only the attributes and states under investigation.

### 27.1. Console cannot read HttpOnly

`document.cookie` does not display `HttpOnly` cookies. This is expected behavior. The DevTools Application panel can display cookies to the person controlling the browser.

Do not conclude a cookie was not created merely because `document.cookie` omits that cookie name.

### 27.2. Testing actual SameSite behavior

Use two test origins/sites under your control. Observe cookies during:
- Top-level navigation.
- Same-origin Fetch.
- Cross-origin Fetch with credentials include.
- Cross-site iframe.
- Requests from a same-site subdomain.

Record browser versions and privacy settings. Do not infer from one browser that all browsers behave identically.

## 28. Lab A — Creating and inspecting session cookies

In an HTTPS lab application:
1. Log in using a test account.
2. The server generates a random session ID.
3. The response sends a `__Host-session` cookie with `Path=/`, `Secure`, `HttpOnly`, and `SameSite=Lax`.
4. Open DevTools → Application → Cookies.
5. Verify the cookie attributes.
6. Open Network and confirm authenticated requests send the cookie.
7. Test `document.cookie` and observe that the `HttpOnly` cookie does not appear.

Do not use production session cookies for the lab.

## 29. Lab B — Session fixation and rotation

Create a lab flow with an anonymous pre-login session. Record the pre-login session ID in server test logs using a fingerprint that cannot be used for authentication.

Log in successfully and verify:
- The server generates a new ID.
- The old ID is revoked.
- Post-login requests use only the new session.
- The old session cannot access authenticated endpoints.

Do not print real session IDs to the Console or save them in screenshots. Use a short hash fingerprint solely for verification.

## 30. Lab C — SameSite and CSRF

Use two lab sites:
- App with cookie session.
- Different-site test page.

Try state-changing GET and POST requests in a simulated environment. Compare `SameSite` `Strict`, `Lax`, and `None`; observe whether cookies are sent.

Then implement CSRF tokens and Origin validation on the server. Verify requests missing a token or having an invalid Origin are rejected. Do not test against real accounts or third-party websites.

## 31. Lab D — Logout and revocation

Log in across two browser tabs in the same profile:
1. Verify both tabs share the same session.
2. Log out in the first tab using a CSRF-protected POST.
3. The server revokes the session and expires the cookie.
4. The second tab calls an API next.
5. Verify the server returns `401`/closes real-time connections and the UI transitions state appropriately.
6. Try using the old session ID in the lab environment and verify the server rejects it.

Do not include cookie values in reports.

## 32. Authentication session cookie review checklist

- [ ] Session cookies contain random identifiers, not passwords or PII.
- [ ] Session IDs are generated with a CSPRNG and have sufficient entropy.
- [ ] Production session cookies have `Secure`.
- [ ] Session cookies have `HttpOnly`.
- [ ] `SameSite` is explicitly declared to match application flows.
- [ ] Prefer host-only cookies; set `Domain` only when sharing is genuinely required.
- [ ] Use `Path=/` for `__Host-` cookies.
- [ ] Use the `__Host-` prefix when browser support and architecture allow.
- [ ] Do not rely on `Path` to isolate same-origin applications.
- [ ] Cookie expiry and server session timeouts are managed separately.
- [ ] Appropriate idle timeouts and absolute timeouts exist.
- [ ] Rotate session IDs after login and privilege level changes.
- [ ] Revoke server-side sessions on logout, account lockout, or credential reset.
- [ ] Logout uses POST and has CSRF defenses.
- [ ] Delete cookies using the exact name, Domain/host-only scope, and Path.
- [ ] Do not log `Cookie`, `Set-Cookie`, session IDs, or bearer tokens.
- [ ] Do not place session credentials in URLs/query strings.
- [ ] Protect state-changing endpoints against CSRF.
- [ ] Do not treat CORS or `SameSite` as the sole CSRF mitigation.
- [ ] Verify Origin/Fetch Metadata for sensitive endpoints when appropriate.
- [ ] Backend authenticates and authorizes every request.
- [ ] Revalidate permissions for long-lived sessions and real-time connections.
- [ ] Check third-party cookie restrictions and partitioning if using iframes/SSO.
- [ ] Cache sensitive responses according to appropriate policies.
- [ ] Verify TLS, HSTS, and trusted proxy configuration.
- [ ] Test actual behavior on target browsers.
- [ ] Use test profiles and accounts; do not put cookies in screenshots/tickets.

## 33. Common misconceptions

| Statement | Assessment | Explanation |
| --- | --- | --- |
| "The cookie is the entire session." | **False** | Cookies typically hold only the session ID; the server manages session state. |
| "Session cookies expire when the server session expires." | **False** | Browser cookies and server sessions have separate lifetimes. |
| "Closing the browser always revokes the session." | **False** | Server-side sessions may remain valid or the browser may restore session cookies. |
| "HttpOnly makes cookies invisible in DevTools." | **False** | HttpOnly blocks page JavaScript; DevTools can manage/display cookies. |
| "HttpOnly stops XSS from making authenticated requests." | **False** | The browser still automatically sends cookies; XSS can call APIs within the session. |
| "Secure automatically enables HTTPS for the website." | **False** | Secure only controls sending cookies over secure transport. |
| "SameSite Strict and same-origin are the same." | **False** | Site and origin are two different concepts. |
| "SameSite is enough against all CSRF." | **False** | Same-site subdomains, special flows, and CSRF tokens/Origin must be evaluated. |
| "CORS blocks all CSRF requests." | **False** | CORS primarily controls reading responses; requests can still be sent. |
| "Domain=.example.test is safer than Domain=example.test." | **False** | Leading dots create no scope difference in modern browsers. |
| "Path=/admin isolates cookies from other same-origin apps." | **False** | Path is not a security boundary between same-origin applications. |
| "A cookie with Max-Age 30 days means the session lives 30 days." | **False** | The server can expire or revoke the session earlier. |
| "Deleting the cookie is a secure logout." | **False** | The server must revoke the session so copied credentials become invalid. |
| "Changing the session ID after login is unnecessary." | **False** | Rotation prevents session fixation. |
| "The __Secure- prefix is identical to __Host-." | **False** | `__Host-` also requires `Path=/` and no `Domain`. |
| "SameSite=None guarantees third-party cookies are always sent." | **False** | Browser privacy policies can block third-party cookies. |
| "Session cookies should hold roles and permissions so the server skips lookups." | **False** | Permissions must be verified from trusted state; cookies are client-side credentials. |
| "CSP replaces HttpOnly and CSRF tokens." | **False** | These mechanisms protect against different risk layers. |

## 34. Summary

An authentication session cookie is a credential automatically sent by the browser on matching requests. The cookie should carry a random session identifier, while the server manages identity, permissions, lifetimes, and revocation status. `Secure` protects transmission over secure transport; `HttpOnly` restricts JavaScript from reading cookies; `SameSite` reduces certain cross-site requests; `Domain`, `Path`, and prefixes determine cookie scope.

Cookie attributes do not replace a secure session lifecycle. The server needs to rotate IDs after login to prevent fixation, apply idle/absolute timeouts, verify permissions on each request, and revoke sessions on logout or security events. Logout must both revoke the session server-side and expire the cookie in the exact scope.

Because cookies are automatically sent by browsers, applications need CSRF defenses. `SameSite`, CSRF tokens, Origin/Fetch Metadata validation, and CORS have different roles; do not use one mechanism to replace all others. For embedded/third-party use cases, inspect browser privacy policies and partitioning rather than assuming cookies are always sent.

Three principles to remember:

1. **Cookies carry only minimal credentials:** use random session IDs, host-only when possible, `Secure`, `HttpOnly`, and appropriate `SameSite`; never put secrets in URLs or logs.
2. **Server manages session lifecycle:** rotate after login/privilege elevation, enforce idle and absolute timeouts, revoke on logout or credential changes; delete cookies with matching Domain/Path.
3. **Defense in depth:** `SameSite` reduces certain CSRF contexts, CSRF tokens/Origin validation protect state-changing operations, `HttpOnly` reduces script cookie reading, and authorization remains on the backend.

When reviewing session cookies, ask: **what does the cookie contain, which hosts/paths/contexts does the browser send it to, are Secure/HttpOnly/SameSite attributes appropriate, is the session ID rotated after login, does the server enforce timeouts and revocation, does logout handle both server and browser, and do state-changing requests have CSRF defenses?** Answering these questions keeps login sessions convenient while controlling session hijacking risks.
