# Authentication cookie

**Authentication cookie** is a cookie set by an application or authentication system so that the browser attaches it to requests, thereby maintaining a logged-in state or referencing an authenticated session. A cookie typically contains a random session identifier; the server uses that identifier to look up the session record and determine the corresponding principal. Because the browser automatically sends cookies according to domain, path, secure context, and SameSite rules, cookies provide a seamless login experience, but they also introduce risks of CSRF, session fixation, session hijacking, and overly broad scope configuration.

This lesson belongs to the **Cookies and browser** chapter in the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. Learners need to understand how the browser stores and sends cookies, distinguish cookies from sessions, choose `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, `Expires`, and `Max-Age` attributes, protect cookies against XSS/CSRF, manage session lifecycles, and model trust boundaries between the browser, application, reverse proxy, and authentication system.

The key point: **a cookie is a mechanism for storing and transferring data between the browser and the server; a cookie by itself does not prove who the user is**. Login evidence is verified beforehand, the server creates a session, and it binds the cookie to that session. Every request using a cookie still needs to be checked for session state, permissions, and business context.

## 1. How do cookies work?

HTTP is fundamentally a request/response protocol. Without a state-maintenance mechanism, each request is independent, and the server does not automatically know that two requests come from the same login session. Cookies provide a way for the browser to store a name/value pair sent by the server and automatically attach it to matching requests.

Basic flow:

1. The user logs in with a password, passkey, MFA, or another accepted mechanism.
2. The server verifies the credentials, checks the account, and creates a session.
3. The server sends a response with a `Set-Cookie` header containing the session cookie and protection attributes.
4. The browser stores the cookie according to its policy.
5. For subsequent requests matching the cookie scope, the browser automatically sends the `Cookie` header.
6. The server reads the session identifier, looks up the session record, checks its state, and builds a principal for the request.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as Authentication Server
    participant S as Session Store
    U->>B: Submit login credentials
    B->>A: POST /login
    A->>A: Verify credentials and account
    A->>S: Create new session
    S-->>A: Random Session ID
    A-->>B: Set-Cookie: __Host-session=...
    B->>B: Store cookie according to attributes
    B->>A: GET /profile + Cookie
    A->>S: Look up session and check state
    S-->>A: Principal and session permissions
    A-->>B: Return authorized data
```

A cookie does not replace the authentication step. It is the **bearer of the session credential** in post-login requests.

### 1.1. Example of a response setting a cookie

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json

{"authenticated":true}
```

`RANDOM_OPAQUE_VALUE` is an illustrative placeholder, not a real session value. A session cookie may omit `Expires` or `Max-Age`, causing the browser to treat it as a session cookie in terms of storage behavior. However, **the session on the server still needs its own expiry**; closing the browser or deleting the cookie does not automatically guarantee that the server has revoked the session.

### 1.2. How does the browser send cookies?

The browser automatically decides which cookies match the URL, scheme, path, SameSite context, and other attributes. A request typically contains:

```http
GET /profile HTTP/1.1
Host: app.example.org
Cookie: __Host-session=RANDOM_OPAQUE_VALUE
```

Client JavaScript does not need to manually add the `Cookie` header; the browser manages this header and regular JavaScript is not allowed to set it directly. With `fetch`, the `credentials` option controls sending credentials according to browser policy; the default is `same-origin`. For cross-origin requests with cookies, the client must be configured appropriately and the server must allow credentials for the specific origin under CORS.

## 2. How is a cookie different from a session?

Cookies and sessions are often used together, but they are two different components:

| Component | Where it is stored / managed | Role |
| --- | --- | --- |
| **Authentication cookie** | Stored and sent by the browser according to cookie scope. | Carries the session ID or related credential. |
| **Session record** | Server-side store, database, cache, or session service. | Stores login state, principal, lifetime, authentication context, and necessary metadata. |
| **Principal** | Constructed by the server for the request after checking the session. | Represents the security identity and permission context. |
| **Authorization policy** | Managed by the server/service. | Decides what the principal is allowed to do on a resource. |

For example, the cookie contains a random string `sid=...`; the server stores the corresponding record:

```json
{
  "session_id_hash": "stored-verifier-or-keyed-hash",
  "user_identity_id": "usr-57",
  "account_id": "acct-91",
  "tenant_id": "org-7",
  "created_at": "2026-11-22T05:00:00Z",
  "last_seen_at": "2026-11-22T05:10:00Z",
  "absolute_expires_at": "2026-11-22T13:00:00Z",
  "status": "active",
  "authentication_context": {
    "method": ["passkey"],
    "user_verified": true
  }
}
```

This is a conceptual example. The server does not need to store every claim in the session; it only stores the data needed to determine state and enforce policy. Do not store passwords, OTP seeds, private keys, or unnecessary sensitive tokens in the session record.

### 2.1. What advantages does an opaque session ID usually have?

With a server-side session, the browser only holds an unpredictable random identifier. When the session is revoked, the server marks the record inactive; the old cookie becomes invalid. The server can also update roles, tenant, or account status without waiting for a self-contained JWT to expire, provided requests look up session state according to policy.

The identifier must be generated by a CSPRNG with sufficiently high entropy, and must not contain user IDs, emails, timestamps, or predictable information. A hash/HMAC of the session ID can be stored server-side to reduce the impact if the session store is read; the storage scheme must preserve lookup capability and rotation.

### 2.2. Is a cookie containing a JWT different?

Some applications place a JWT or signed token inside a cookie. In that case, the server can verify the signature and claims instead of looking up a traditional session record. However:

- The cookie is still sent automatically by the browser, so **CSRF risk still exists**.
- `HttpOnly` prevents JavaScript from reading the cookie, but XSS can still send requests from the compromised page.
- Self-contained JWTs are difficult to revoke immediately if resource servers only check the signature and expiration.
- If a cookie contains a token, audience, scope, expiry, and the refresh mechanism must be restricted; do not treat a valid signature as sufficient authorization.
- Tokens in cookies must not be misused across purposes between an ID token and an access token.

Choose a server-side session or a token-based session according to architectural needs. Do not stuff the entire profile, sensitive permissions, or personal data into a cookie just because the cookie is signed.

## 3. Security attributes of an authentication cookie

Cookie attributes determine how the browser stores, sends, and allows script access to the cookie. Example:

```http
Set-Cookie: __Host-session=RANDOM_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

This is an illustrative configuration. The actual lifetime must match the server's session policy.

### 3.1. Secure

`Secure` requires the browser to send the cookie only over a secure channel, typically HTTPS. Authentication cookies must enable this attribute to avoid sending the session ID over an unencrypted HTTP connection.

- Deploy HTTPS end-to-end, including connections from the reverse proxy to the backend according to security requirements.
- Do not disable TLS verification or allow downgrades just to support a misconfigured production environment.
- Configure HSTS appropriately to reduce the chance of the browser accessing the site over HTTP.
- Check whether the proxy forwards the scheme correctly and does not cause the application to issue cookies without `Secure`.

### 3.2. HttpOnly

`HttpOnly` prevents regular JavaScript from reading the cookie through APIs such as `document.cookie`. This reduces the risk of XSS directly stealing the session ID.

However, HttpOnly **does not prevent XSS from performing actions on behalf of the user**. Malicious script running in a valid origin can still call APIs; the browser attaches the cookie automatically. Therefore, output encoding, sanitization, an appropriate CSP, dependency control, and CSRF protection are still needed.

Do not mark cookies that JavaScript needs to read as authentication cookies unless there is a clear architectural reason. Access tokens/session secrets in localStorage are not inherently safer than HttpOnly cookies.

### 3.3. SameSite

`SameSite` controls whether the browser sends the cookie in different site contexts. This is a layer to mitigate CSRF, but you must properly understand the concepts of **site** and **origin**:

- **Same-origin** considers scheme, host, and port.
- **Same-site** considers the site according to browser rules (modern browsers typically use schemeful site and registrable domain); two subdomains can be same-site yet different origins.

Main values:

| Value | General behavior | When to consider |
| --- | --- | --- |
| `Strict` | Does not send the cookie in cross-site contexts. | The application can accept that users may have to re-navigate or log in again in some flows coming from another site. |
| `Lax` | Allows the cookie in certain safe top-level navigations according to browser rules; restricts many other cross-site requests. | Usually a suitable starting point for regular web sessions. |
| `None` | Allows sending the cookie in cross-site contexts if the browser permits; requires `Secure`. | Some SSO/iframe architectures or cross-site integrations may need it, but additional CSRF defense is required. |

Do not rely on browser defaults. Explicitly set `SameSite` according to product flows and test on supported browsers. Third-party cookie policies may differ across browsers and change over time; `SameSite=None` does not guarantee third-party cookies will always be stored/sent.

### 3.4. Domain

If the `Domain` attribute is omitted, the cookie is a **host-only cookie** and is only sent to the host that set it. If `Domain=example.org` is set, the cookie can be sent to that domain and matching subdomains.

For authentication cookies, prefer host-only to reduce scope. A cookie with a broad Domain like `.example.org` can be sent to many subdomains, including legacy subdomains, subdomains managed by other teams, or a host vulnerable to takeover.

Domain cannot be used to set a cookie for a disallowed public suffix. All subdomains and trust boundaries must be reviewed before sharing a session across multiple applications.

### 3.5. Path

`Path` restricts the request paths to which the browser sends the cookie, for example `Path=/app`. Path is useful to reduce unnecessary cookie transmission, but it **is not a reliable security boundary between applications on the same host**. Another application on the same host can make requests to the matching path and has capabilities to affect it depending on the environment.

For host-level authentication cookies, `Path=/` is usually required for the whole application. Combining with the `__Host-` prefix requires Path to be `/` and no Domain.

### 3.6. Expires and Max-Age

- `Expires` specifies the cookie expiration timestamp as an HTTP date/time.
- `Max-Age` specifies the cookie lifetime in seconds; when both appear, browsers typically prioritize `Max-Age` per current cookie standards.
- Omitting both attributes usually creates a session cookie, though browser session-restoration behavior may vary.

Cookie expiry is client-side (browser); server-side session expiry is server-side. If the cookie still exists but the session record has expired, the server must reject it. If the server revokes the session, the old cookie must become useless even if the browser still stores it.

### 3.7. __Host- and __Secure- prefixes

Some browsers support cookie name prefixes to enforce setting conditions:

- `__Secure-`: the cookie must be set in a secure context with the `Secure` attribute.
- `__Host-`: requires a secure context, the `Secure` attribute, `Path=/`, and no `Domain`, tying the cookie to a specific host.

Example:

```http
Set-Cookie: __Host-session=RANDOM_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
```

Prefixes are an additional protection layer, not a replacement for session verification, CSRF defense, or subdomain management. Test on target browsers and do not assume all older clients enforce prefixes identically.

## 4. Cookie scope and browser trust boundaries

Cookies are enforced by the browser based on host/domain, path, scheme, expiry, and SameSite context. These rules establish a credential-sending boundary, but **do not equate to access rights within the application**.

### 4.1. Host-only cookies are generally safer

Suppose the main application is at `app.example.org`, while an old blog is at `legacy.example.org`. If the session cookie has `Domain=example.org`, the browser may send it to both matching hosts. If the blog has a vulnerability or is taken over, the exposure/impact scope increases.

A host-only cookie for `app.example.org` restricts sending to `legacy.example.org`. If multiple applications need shared login, use SSO/IdP and designed token/session handoff flows rather than arbitrarily sharing a broad-domain cookie.

### 4.2. Same-site is not same-origin

`https://app.example.org` and `https://admin.example.org` can be same-site yet different origins. A page on another subdomain can generate requests to the app; SameSite=Lax/Strict is not a barrier against all requests from same-site subdomains. Origin/CSRF token checks and proper authorization are needed.

Also remember that `http://example.org` and `https://example.org` can be treated differently under a schemeful SameSite context. Do not assume hosts under the same registrable domain always have identical cookie behavior.

### 4.3. Third-party cookies and partitioning

Cookies used in cross-site embedded contexts, iframes, or trackers may be subject to browser third-party cookie policies and partitioning. Some browsers block, restrict, or partition third-party cookies; support can change.

If a product relies on cross-site cookies for SSO or embedded apps:

- Test on supported browsers/platforms.
- Prefer redirects/top-level navigation or appropriate federation standards when possible.
- Do not depend on third-party cookies as the sole mechanism for maintaining a session.
- Evaluate `SameSite=None; Secure`, partitioned cookies, and UX impact.
- Maintain CSRF controls and state/nonce verification for linked flows.

## 5. Authentication cookies and CSRF

**Cross-Site Request Forgery (CSRF)** occurs when the user's browser sends a request with automatically attached credentials to a site where the user is logged in, while the request is triggered from another page. Because cookies are sent automatically by the browser, an attacker can cause the user to perform unintended actions.

For example, the user is logged into `bank.example.org`. The attacker creates a page with a form that sends a POST to the money-transfer endpoint. If the browser sends the session cookie and the server does not check CSRF, the request may be processed as a valid user action.

```mermaid
sequenceDiagram
    participant U as User
    participant E as Malicious page
    participant B as Browser
    participant A as Logged-in application
    U->>B: Log into application A
    A-->>B: Set-Cookie session
    U->>B: Open malicious page E
    E->>B: Trigger form/request to A
    B->>A: Send request with matching cookie
    A->>A: Check CSRF token / Origin / policy
    A-->>B: Reject if request is invalid
```

### 5.1. Synchronizer token pattern

With a server-side session, the server can generate a CSRF token bound to the session and place the token into a form or secure response so the frontend sends it back in a header/body. The server compares the token against the session when receiving state-changing requests.

Example:

```html
<form method="post" action="/profile/email">
  <input type="hidden" name="csrf_token" value="SERVER_GENERATED_TOKEN">
  <input type="email" name="email">
  <button type="submit">Update</button>
</form>
```

The token must be unpredictable, bound to the session, and not leaked via URLs/logs. For SPAs, the token can be provided via a protected response and then sent in a custom header; the server must verify the request source and token. Do not use a single static token for all users.

### 5.2. Double-submit cookie pattern

A variant puts the CSRF token in a cookie and requires the client to send back the same value in a header or body. The server checks that the two values match and may use a signed token or session binding to prevent an attacker from setting the cookie themselves.

Double-submit is simple, but care is needed regarding cookie injection from subdomains, Domain scope, and cookie tossing. If an attacker can set a cookie of the same name from a subdomain, merely comparing two values may not be enough. A signed, session-bound double-submit pattern or a synchronizer token may be more suitable.

### 5.3. Checking Origin and Referer

The server can check `Origin` or `Referer` on state-changing requests to confirm the request originates from an allowed origin. Cases where the header is absent must be handled according to policy, and clients must not be allowed to send arbitrary values through an untrusted proxy.

Origin checking is an additional defense layer; combine it with CSRF tokens and an appropriate SameSite setting. Do not use CORS as the sole CSRF measure: CORS primarily controls whether JavaScript can read cross-origin responses, and does not prevent all forms or requests from being sent by the browser.

### 5.4. SameSite does not replace CSRF tokens in all cases

SameSite=Lax/Strict helps reduce cookies in many cross-site requests, but has limitations:

- Same-site subdomains can generate requests that are same-site yet cross-origin.
- Login/SSO flows may require cross-site navigation.
- Browsers and cookie policies may vary.
- Some operations or endpoints that do not adhere to safe HTTP semantics can be triggered unexpectedly.

Use `SameSite` as defense-in-depth; still protect state-changing operations with CSRF tokens, Origin checks, and authorization.

## 6. Authentication cookies and XSS

**Cross-Site Scripting (XSS)** allows malicious code to run within the application's origin. If a cookie lacks HttpOnly, scripts can read the cookie via JavaScript APIs and exfiltrate the session ID. HttpOnly mitigates this direct theft risk.

However, when XSS runs within a valid origin, the browser still automatically sends cookies for requests created by the script. An attacker can read data the page is permitted to read, modify the profile, add recovery methods, or execute transactions depending on the session's permissions.

Necessary combined measures:

- Enable `HttpOnly` for session cookies.
- Escape/sanitize untrusted data according to HTML, attribute, URL, and JavaScript contexts.
- Use CSP with nonce/hash and restrict untrusted script sources where appropriate.
- Control dependencies, templates, uploads, and DOM APIs.
- Protect sensitive operations with re-authentication/step-up and transaction confirmation.
- Limit session permissions, lifetime, and the access scope of each principal.
- Do not place tokens, secrets, or session IDs into the DOM, URL, localStorage, or logs.

HttpOnly is an important attribute, but not a comprehensive XSS solution.

## 7. Session fixation and rotation

**Session fixation** occurs when an attacker causes a victim to use a session identifier that the attacker already knows or controls before the victim logs in. If the server keeps the same identifier after authentication, the attacker can use that same ID to take over the authenticated session.

Key measures:

1. Generate a new session ID after successful login.
2. Rotate the session ID on privilege-level changes, re-authentication, or completing recovery according to policy.
3. Invalidate or revoke the old session.
4. Do not accept a client-chosen session ID as a valid session identifier.
5. Cookies used for sessions must have high entropy and must not contain predictable data.
6. Verify server-side session state before creating the principal.

Example flow:

```mermaid
flowchart TD
    A["Browser has pre-login session"] --> B["User submits credentials"]
    B --> C["Server verifies credentials"]
    C --> D["Revoke previous session ID"]
    D --> E["Generate new session ID with CSPRNG"]
    E --> F["Bind principal and authentication context"]
    F --> G["New Set-Cookie with secure attributes"]
```

Do not just replace the cookie value in the browser. The server must invalidate the old session; otherwise, the old identifier may continue to work.

## 8. Managing the authentication session lifecycle

Cookie expiry and session expiry must be designed together. A session policy typically includes:

- **Idle timeout:** expires after a period with no activity counted as real user activity.
- **Absolute lifetime:** caps the total duration since session creation.
- **Re-authentication/step-up:** requires re-authentication before sensitive actions or after a certain interval.
- **Revocation:** invalidates sessions on logout, device loss, suspected compromise, account suspension, or permission changes.
- **Rotation:** replaces the session identifier upon login, privilege escalation, or a significant security event.

### 8.1. Server-side session expiry

The server should check expiration independently of the cookie. Pseudocode example:

```text
authenticateRequest(request):
    sessionId = readCookie(request, "__Host-session")
    require sessionId exists

    session = lookupSession(hashOrVerify(sessionId))
    require session exists
    require session.status == "active"
    require now < session.absoluteExpiresAt
    require now - session.lastSeenAt < idleTimeout

    account = loadAccount(session.accountId)
    require account.status == "active"

    updateLastSeenAccordingToPolicy(session)
    return principalFor(session, account)
```

Do not update `lastSeenAt` unconditionally for every request if that creates an infinite sliding session. Distinguish genuine user activity, background heartbeats, and automated requests.

### 8.2. Logout and clearing cookies

Logout should revoke the session on the server before or at the same time as instructing the browser to delete the cookie. The response can send a cookie with the same name and same scope with an empty value, a past expiration date, or `Max-Age=0`:

```http
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
```

The cookie scope when deleting must match the cookie that was set; if the old cookie used a different Domain/Path, that exact variant must be handled. Deleting the cookie in the browser without revoking the server-side session can leave a copied session ID active.

### 8.3. Logging out one device vs. all devices

Applications may manage multiple sessions for the same account. Users should be able to view and revoke sessions by device/session if the product supports it. "Log out this device" revokes the current session; "log out all" must revoke all sessions or increment a session version by design. Refresh tokens, access tokens, and sessions in SSO applications may require separate handling.

## 9. Cookies in fetch, CORS, and SSO

### 9.1. fetch credentials

With JavaScript:

```javascript
// Same-origin: the browser sends credentials by default under same-origin policy.
fetch("/api/profile");

// Cross-origin: if the architecture requires cookies, credentials must be explicitly requested.
fetch("https://api.example.org/profile", {
  credentials: "include"
});
```

For cross-origin requests with credentials, the server must return a CORS response for the specific origin, enable `Access-Control-Allow-Credentials: true`, and handle preflight/headers appropriately. Credentials cannot be combined with `Access-Control-Allow-Origin: *` under the CORS specification. CORS does not replace CSRF tokens because the browser can still send certain types of cross-site requests even if script cannot read the response.

### 9.2. SSO and IdP cookies

In SSO, the IdP may use its own cookie to maintain the login session on the IdP's domain. The relying party application has its own cookie/session after completing federation. These two sessions are not a single shared cookie.

Redirect-based OIDC/SAML flows typically include state, nonce, and anti-forgery/replay mechanisms. The RP application's cookie must be set after verifying the federation response and bound to the right login transaction. If the browser blocks third-party cookies, architectures relying on iframe silent authentication may break; fallback designs and browser testing are required.

Do not set a broad Domain cookie just to share a session across sub-applications if federation or an SSO mechanism with clearer trust boundaries can be used.

## 10. Common misconfigurations

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Not enabling `Secure` | The cookie may be sent over an unencrypted connection under matching conditions. | Mandate HTTPS and Secure for authentication cookies. |
| Not enabling `HttpOnly` | XSS can directly read the session cookie. | Enable HttpOnly; also fix XSS because scripts can still act. |
| Not setting `SameSite` explicitly | Behavior depends on browser defaults and may not match expectations. | Choose Strict/Lax/None per flow and test in practice. |
| Using `SameSite=None` without Secure | Modern browsers usually reject the cookie per standard requirements. | Combine None; Secure and CSRF defense. |
| Setting `Domain=example.org` for every app | Cookie leaks to many subdomains, increasing attack surface. | Prefer host-only; expand only with justification and subdomain control. |
| Treating Path as a security boundary | Other applications on the same host may not be isolated as expected. | Do not rely on Path to separate privileges; use host/origin and authorization. |
| Using a fixed session ID before and after login | Session fixation. | Rotate ID after authentication and privilege changes. |
| Only deleting the cookie on logout | Server session may remain active if the ID was copied. | Revoke the session server-side and clear the cookie with matching scope. |
| Relying solely on SameSite against CSRF | Same-site cross-origin or special flows may still carry risk. | Combine CSRF tokens, Origin/Referer checks, and SameSite. |
| Thinking HttpOnly blocks XSS completely | Malicious scripts can still call APIs using auto-sent cookies. | Prevent XSS, use CSP, step-up, and least privilege. |
| Storing access/refresh tokens arbitrarily in cookies | Increases CSRF risk and token exposure via misconfiguration. | Design BFF/session or cookie tokens with clear CSRF protection and lifecycle. |
| Not checking session state server-side | Old cookies may continue to be accepted after an account is locked. | Check expiry, revocation, account, and tenant. |

## 11. Practice scenario: broad-domain cookie and subdomain takeover

**Context:** A learning platform uses `Domain=example.org` for its `session` cookie. The main app is at `learn.example.org`; an old subdomain `promo.example.org` is no longer tightly managed. An attacker takes over the old subdomain and can serve malicious content.

**Analysis:**

1. The broad Domain cookie causes the browser to send the authentication cookie to matching subdomains.
2. The taken-over subdomain falls inside a broader trust scope than intended.
3. If the cookie lacks HttpOnly, scripts can read the cookie; if it has HttpOnly, scripts can still make requests to the application in certain contexts and exploit CSRF/session weaknesses.
4. Same site does not mean same origin or the same trust level.
5. A cookie shared across multiple subdomains increases the impact of a vulnerability in a less-trusted application.

**Redesign:**

- Use a host-only cookie for `learn.example.org`, preferring the `__Host-` prefix with Secure, HttpOnly, Path=/, and no Domain.
- Use SSO/federation if applications genuinely need shared login; do not share a domain-wide session cookie.
- Inventory and protect subdomains, remove unused DNS records, and monitor for takeover.
- Add CSRF token/Origin validation for state-changing operations.
- Rotate sessions after login, revoke old sessions, and set idle/absolute expiry.
- If the old domain cookie was previously used, implement migration and delete the cookie using the old Domain/Path.

## 12. Authentication cookie implementation checklist

- [ ] Cookies only carry an opaque session ID or a purposefully designed credential; they do not contain passwords, OTP seeds, or private keys.
- [ ] Enable `Secure` and `HttpOnly` for authentication cookies.
- [ ] Explicitly set `SameSite` according to the flow and test on target browsers.
- [ ] Prefer host-only cookies; consider `__Host-` with `Path=/` and no Domain.
- [ ] Do not treat `Path` as an authorization or isolation boundary.
- [ ] Use high-entropy random session IDs, rotated after login and privilege elevation.
- [ ] Server checks session state, idle timeout, absolute lifetime, account status, and tenant.
- [ ] Logout revokes the session server-side and deletes the cookie with matching scope.
- [ ] Protect state-changing requests with CSRF tokens and Origin/Referer policy; SameSite is defense-in-depth.
- [ ] Prevent XSS with output encoding, sanitization, CSP, and dependency control; understand HttpOnly does not block script actions.
- [ ] Audit Domain/subdomains, proxies, TLS termination, CORS, and fetch credentials.
- [ ] Do not depend on third-party cookies for critical flows if browsers may block them.
- [ ] Do not write session IDs, cookie headers, or tokens into logs/tracing.
- [ ] Test session fixation, CSRF, XSS impact, cookie tossing, expiry, logout, and multi-device revocation.

## 13. Self-check questions

**1. Does an authentication cookie authenticate the user by itself?**  
No. It carries a session identifier or credential verified by the server. Identity and state are determined through server-side session/account mapping.

**2. Does `HttpOnly` prevent all impacts of XSS?**  
No. It prevents regular JavaScript from reading the cookie, but scripts running in the origin can still send requests and the browser attaches the cookie automatically.

**3. Why should authentication cookies have `Secure`?**  
So that the browser only sends the cookie over a secure channel, typically HTTPS, reducing the risk of session exposure over unencrypted connections.

**4. How do SameSite and Same-origin differ?**  
Same-origin checks scheme, host, and port; SameSite checks site context per browser rules. Two subdomains can be same-site yet different origins.

**5. Does an expired cookie guarantee that the server session has been deleted?**  
No. Cookie expiry is browser-side; the server must manage session expiry/revocation independently.

**6. Why must the session ID be rotated after login?**  
To prevent a pre-authentication session identifier known or controlled by an attacker from continuing to be used after privileges have been elevated.

**7. Does SameSite=Lax completely eliminate CSRF?**  
No. There are same-site cross-origin contexts and special browser flows. CSRF tokens, Origin checks, and authorization should be combined.

**8. Can a broad Domain cookie be shared across all subdomains to implement SSO?**  
It should not be the default. That widens the trust surface; SSO/federation with per-application cookies usually provides clearer boundaries.

**9. On logout, is simply deleting the cookie in the browser enough?**  
No. The server must revoke the session so that any copied cookie/session ID is no longer accepted.

**10. Does a cookie containing a JWT eliminate CSRF risk?**  
No. If the browser sends the cookie automatically, requests can still be subject to CSRF. JWTs need proper issuer/audience/expiry verification and a revocation strategy; the cookie still requires appropriate attributes and CSRF defense.

**Remember:** Authentication cookies help the browser maintain sessions, but they also cause credentials to be sent automatically under browser rules. Limit cookie scope, enable appropriate Secure/HttpOnly/SameSite attributes, use unpredictable session IDs with rotation, validate session state server-side, protect against CSRF/XSS, and properly revoke sessions on logout or incident.
