# Session cookies — protecting login identity in the browser

> **Chapter:** Cookie security  
> **Objective:** Understand session cookies and session IDs, how browsers attach cookies to requests, how to design security attributes, manage the session lifecycle, prevent session fixation and session theft, and verify behavior in DevTools.

## 1. What is a session cookie?

When a user logs in to a web application, the server needs to recognize which subsequent requests belong to which login session. A common approach is to create a **session** on the server and send the browser a cookie containing a session identifier (**session ID**).

Basic flow:

1. The user submits login credentials over an HTTPS connection.
2. The server verifies the credentials and creates a new session.
3. The server sends a cookie containing the session ID via the `Set-Cookie` header.
4. The browser stores the cookie and automatically attaches it to matching requests.
5. The server reads the session ID, looks up the corresponding session, and checks the user's state, expiration, and permissions.

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant S as Web server
    participant DB as Session store
    U->>S: POST /login (credentials)
    S->>DB: Authenticate and create new session
    DB-->>S: Session ID + session state
    S-->>U: 200 OK + Set-Cookie: session=...
    U->>S: GET /account + Cookie: session=...
    S->>DB: Look up session and permissions
    DB-->>S: Valid session
    S-->>U: 200 OK (account data)
```

The cookie typically contains only **a random, unpredictable identifier**. Business data such as user ID, roles, access permissions, login timestamp, and authentication state should be managed on the server or inside a properly designed token structure. Never place passwords, sensitive personal data, or the entire user profile inside a cookie merely to avoid server-side session storage.

### Two different meanings of "session cookie"

In browser documentation, a *session cookie* sometimes means a cookie **without** `Expires` or `Max-Age`, so the browser treats it as scoped to the current browsing session. In applications, *session cookie* usually refers to the cookie used to identify a login session. These two usages are not completely synonymous:

- A login cookie may be a browser-session cookie if it has no expiration attribute.
- An application may set `Max-Age` on a session ID cookie while still enforcing a separate login session lifetime on the server.
- Browser session restore can recover session cookies after reopening the browser; do not rely on closing the window to guarantee a session has been revoked.

**Security expiration of a session must be enforced by the server.** Clearing the cookie in the browser only removes the client copy; it does not by itself invalidate a copied or stolen session ID.

## 2. When is a cookie sent?

The browser decides whether to send a cookie based on its attributes and the request context:

- Host-only or `Domain` determines which hostnames receive the cookie.
- `Path` restricts matching request paths.
- `Secure` restricts transmission to secure connections.
- `SameSite` governs sending cookies in same-site/cross-site contexts.
- `Expires` or `Max-Age` defines when the cookie expires in the browser.
- Browser privacy policies may block or partition third-party cookies.

Cookies are not separated by port the way origins are. Two applications on the same hostname on different ports may still interact with cookies based on host/path. Therefore, do not use ports or `Path` as a security boundary between untrusted applications.

### Host-only cookies and Domain cookies

If the server omits the `Domain` attribute, the cookie is **host-only** and is sent only to the exact host that issued it.

```http
Set-Cookie: session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

If `Domain` is set, the cookie can be sent to that domain and matching subdomains:

```http
Set-Cookie: session=opaque-id; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

Broad-domain cookies can increase risk across subdomains. If `uploads.example.com` allows users to host arbitrary content, sharing a sensitive session cookie across all of `example.com` can open additional attack paths. Only use `Domain` when sharing cookies across hosts is genuinely required.

Browsers normally reject a `Domain` pointing to a public suffix such as `com` or `co.uk`. This prevents a website from setting cookies on a suffix shared by many different entities.

### `Path` is not a trust boundary

Example:

```http
Set-Cookie: admin-session=opaque-id; Path=/admin; Secure; HttpOnly
```

`Path=/admin` affects which requests have the cookie attached by the browser, yet it does not securely isolate the `/admin` application from the `/shop` application on the same host. Applications sharing an origin can access many same-origin resources and JavaScript under SOP; do not rely on `Path` to separate tenants or secret data.

## 3. Important security attributes

A sensitive session cookie should usually start from a narrow configuration:

```http
Set-Cookie: __Host-session=opaque-random-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

| Attribute | Effect | Limitations |
| --- | --- | --- |
| `Secure` | Sends the cookie only over a secure connection per cookie rules | Does not authenticate the user or prevent XSS |
| `HttpOnly` | JavaScript cannot read the value via `document.cookie` | XSS can still send same-origin requests using the user's session |
| `SameSite=Lax` | Reduces cookie sending in many cross-site requests | Does not replace CSRF tokens and allows top-level navigation exceptions |
| `SameSite=Strict` | Restricts cookies more strictly in cross-site contexts | Can affect login/navigation flows arriving from external links |
| `SameSite=None` | Allows cookies in cross-site contexts when other conditions are met | Requires `Secure`; browsers may still block third-party cookies |
| `Path=/` | Sends the cookie to matching paths on the host | Does not create a security boundary between applications on the same host |
| No `Domain` | Host-only cookie | Does not share the cookie with subdomains |

`HttpOnly` is particularly useful for session IDs: it reduces the ability of scripts to read and directly exfiltrate the cookie value. However, if the application has XSS, malicious scripts can call APIs using the existing browser session, read data the application is allowed to read, or act on the user's behalf. You must still defend against XSS using output encoding, avoiding dangerous DOM sinks, CSP, and Trusted Types when appropriate.

### The `__Host-` prefix

Browsers supporting the `__Host-` cookie prefix require:

- `Secure` is present.
- `Path=/` is present.
- No `Domain` attribute is present.

Example:

```http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

This prefix binds the cookie strictly to the host that set it, limiting certain types of cookie tossing from subdomains. It does not replace secure session ID generation, ID rotation, or server-side session invalidation. If a system requires cookies across multiple subdomains, `__Host-` does not fit that sharing need; re-evaluate the trust boundaries.

## 4. Generating secure session IDs

A session ID is a **bearer credential**: anyone holding a valid ID who can send a matching request can be recognized by the server as that session, unless the application enforces additional binding mechanisms.

Session IDs need to:

1. Be generated with a cryptographically secure pseudorandom number generator (**CSPRNG**).
2. Have sufficient entropy to resist guessing or brute-force attacks.
3. Contain no direct information such as email, username, role, or predictable timestamps.
4. Never be reused across different users or login sessions.
5. Be transmitted over HTTPS and never appear in URLs, logs, analytics, or referrers.

Illustrative example:

```js
import { randomBytes } from "node:crypto";

function createSessionId() {
  return randomBytes(32).toString("base64url");
}

const sessionId = createSessionId();
```

This example generates 32 random bytes (256 bits) before encoding. Use the appropriate CSPRNG API for your platform; never use `Math.random()`, timestamps, incrementing integers, or hashes of usernames as session IDs.

Do not place session IDs in query strings:

```text
Insecure: https://app.example.com/account?session=opaque-id
Safer:    cookie sent via HTTPS request header
```

URLs can be recorded in browser history, reverse proxy logs, server logs, analytics, and `Referer` headers. Cookies with proper security attributes reduce these exposure channels.

## 5. Session lifecycle: creation, rotation, expiration, and revocation

The cookie is only the carrier of the session ID; the server is what decides whether the session remains valid. A typical lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> Authenticated: Successful login / create new ID
    Authenticated --> Rotated: Privilege change / re-login / step-up
    Rotated --> Authenticated: New ID takes effect
    Authenticated --> Expired: Idle timeout or absolute timeout
    Authenticated --> Revoked: Logout / admin revocation / risk detected
    Expired --> [*]
    Revoked --> [*]
```

### Session fixation and ID rotation

**Session fixation** occurs when an attacker causes a victim to use a session ID that the attacker already knows. If the application keeps that same ID after the user logs in, the attacker can reuse the known ID to hijack the authenticated session.

Essential measures:

- Generate a new session ID after successful login.
- Rotate the ID when the user elevates privileges, changes password, or completes strong authentication.
- Invalidate the old ID upon rotation; never allow the old ID to continue accessing sensitive data.
- Never accept session IDs from URLs or user-chosen parameters.
- The session cookie should be re-issued by the server after authentication with consistent security attributes.

Conceptual example:

```text
Before login: session ID = anonymous-123
Successful login
After login:  session ID = random-new-id
Old ID:       revoked
```

### Idle timeout and absolute timeout

There should be at least two types of expiration:

- **Idle timeout:** the session expires if there is no valid activity within a configured window.
- **Absolute timeout:** the session expires after a maximum total duration since creation or authentication, even if the user remains active.

Illustrative policy example: an administrative session expires after 15 minutes of inactivity and a maximum of 8 hours from authentication. Actual numbers must reflect sensitivity, user needs, risk, and organizational policy.

Do not simply set a long `Max-Age` on the cookie and treat that as the session timeout. The server must check creation time, last activity time, revocation state, and authentication conditions for the session.

### Logout must revoke on the server

When a user logs out:

1. The server validates the logout request and protects against CSRF.
2. The server marks the current session ID as revoked or deletes the corresponding session from the session store.
3. The server returns `Set-Cookie` to delete the cookie with the same name, `Domain`/host scope, and `Path` used when creating it.
4. The application clears sensitive UI data and avoids caching account content.

Example deleting a host-only cookie:

```http
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

Deleting the cookie in the browser **is not enough** if the server still accepts the old session ID. If the ID was copied, an attacker can keep sending it until the server expires or revokes it.

## 6. Session theft: what happens when a cookie is stolen?

Because a session ID is a bearer credential, an attacker who obtains the ID can try replaying the session from another client. Some leakage paths:

- XSS reading cookies if `HttpOnly` is missing, or reading data from DOM/storage.
- Malware or malicious browser extensions with permission to read browser data.
- Insecure connections or misconfigured TLS exposing data in transit.
- Session IDs appearing in URLs, logs, screenshots, support tickets, or analytics.
- Untrusted subdomains overwriting same-named cookies when cookie domain scope is too broad.
- Shared computers left logged in or sessions kept valid for too long.

Mitigation layers:

| Measure | Risk reduced |
| --- | --- |
| HTTPS across the whole application and `Secure` | Prevents session cookies from being sent over plain HTTP |
| `HttpOnly` | Prevents JavaScript from directly reading the cookie value |
| `SameSite` + CSRF protection | Reduces forged requests relying on automatic cookie attachment |
| Host-only cookies / `__Host-` | Narrows host scope and certain subdomain risks |
| CSP, Trusted Types, output encoding | Reduces XSS exploitability |
| Session rotation, idle/absolute timeout | Limits the window and value of an exposed session |
| Logout/revocation and device management | Allows revoking suspected compromised sessions |
| Re-authentication for sensitive actions | Limits damage if an active session is hijacked |

### Should sessions be bound to IP or User-Agent?

IP addresses and User-Agents can change due to mobile networks, VPNs, proxies, browser updates, or NAT. Hard binding to IP can lock out legitimate users, while attackers on the same network or device can still bypass it.

Device/location signals can be used as **risk signals** to detect anomalies, but IP or User-Agent should not be treated as authentication secrets. For high-risk actions, requiring re-authentication or strong authentication makes more sense.

## 7. Session cookies and XSS

`HttpOnly` protects **the cookie value from JavaScript**, rather than making the application immune to XSS.

Suppose a page has XSS and the session cookie is set as:

```http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

A malicious script cannot read `document.cookie` to steal the session ID. Yet it can send same-origin requests:

```js
// When running in the app's origin, the browser can automatically attach the session cookie.
fetch("/api/profile", {
  credentials: "same-origin",
});
```

Therefore, XSS can still read responses the page is allowed to read or act inside the user's session. Defending against this requires:

- Context-appropriate output encoding for HTML, attributes, URLs, and JavaScript.
- Avoiding assigning untrusted strings to `innerHTML`; preferring `textContent` or safe DOM APIs.
- Sanitizing HTML when rendering rich text is truly necessary.
- Using strict CSP and Trusted Types where supported by the platform.
- Limiting session privileges and lifetime; requiring re-authentication for critical actions.

## 8. Session cookies and CSRF

Browsers automatically attach matching cookies to requests. This is convenient for sessions, yet it is also the basis of **Cross-Site Request Forgery (CSRF)**: another website can cause the browser to send a request to a logged-in application.

For example, a malicious page creates a form:

```html
<form action="https://bank.example/transfer" method="POST">
  <input name="to" value="attacker">
  <input name="amount" value="1000">
</form>
```

If the endpoint lacks CSRF protection, the session cookie may be sent in some contexts and the server may execute an unintended transaction. The malicious page does not need to read the response to cause an impact.

Common defense layers:

1. **CSRF token:** a token bound to the session or request, verified by the server on state-changing operations.
2. **`SameSite` cookies:** reduce cookie sending in many cross-site contexts, without replacing full CSRF protection.
3. **`Origin`/`Referer` validation:** verify request origin on appropriate endpoints.
4. **Fetch Metadata:** inspect `Sec-Fetch-Site`, `Sec-Fetch-Mode`, and related headers as supplementary signals.
5. **Proper HTTP methods:** never use GET for transferring funds, changing passwords, or mutating state.

Do not use CORS as an anti-CSRF mechanism. A simple form request can be sent without a preflight; CORS mainly restricts scripts from reading responses.

## 9. Designing session cookies across multiple subdomains

Suppose a system has:

```text
app.example.com       — customer interface
admin.example.com     — administration
uploads.example.com   — user-uploaded content
api.example.com       — API
```

Hosts may be same-site yet cross-origin. Sharing cookies with `Domain=example.com` sends the cookie to many subdomains, including lower-trust hosts.

Before sharing cookies, ask:

- Do all subdomains truly need the same session?
- Which subdomains accept user-controlled content?
- Can host-only cookies and a separate SSO/authorization flow be used instead?
- Could cookies be overwritten or collide by name across applications?
- Are CORS, CSRF, and authorization mistakenly assuming same-site equals same-trust?

For sensitive applications, host-only cookies are usually the better starting choice. If shared login is needed, consider designing SSO with short-lived tokens, explicit audiences, and allowlisted redirect URIs, rather than widening the session cookie across the entire domain without risk assessment.

## 10. Session stores and server architecture

In a server-side session model, the cookie holds only the session ID; session data resides in a store such as a database or dedicated cache.

A session record may include:

| Field | Purpose |
| --- | --- |
| Session ID or hash of ID | Session lookup key |
| User ID | Authenticated principal |
| Created at | Session creation time |
| Last activity | Idle timeout check |
| Absolute expiry | Maximum lifetime |
| Authenticated at / auth level | Authentication timestamp and level |
| Revoked state | Session revocation |
| Device/risk metadata | Risk evaluation signals, not authentication secrets |

In multi-instance systems, the session store must be shared or synchronized by architecture; do not rely on single-process memory if requests can hit different servers. On logout or revocation, every instance must observe the updated state promptly.

If storing hashed session IDs in the database, the server reduces impact if the session store is read unauthorizedly. This design must be applied consistently across creation, lookup, and revocation; never use a weak hash or make the session ID predictable.

Some systems use cookies containing signed tokens instead of a session store. That requires managing expiration, key rotation, revocation, audience, issuer, and replay risk. A validly signed token does not automatically support immediate revocation unless the architecture includes revocation mechanisms or sufficiently short lifetimes.

## 11. Practice: observing session cookies in DevTools

Practice on a local or staging application you control, using test accounts and never recording real session IDs in documentation.

### Step 1 — Log in and inspect the response

1. Open DevTools → **Network**.
2. Log in to the test application.
3. Select the login endpoint response.
4. Inspect `Set-Cookie`: cookie name, `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, and expiration.

Expected: the session cookie has configuration aligned with host boundaries and cross-site needs; the session ID does not appear in the URL.

### Step 2 — Inspect cookies sent in requests

1. Load the account page.
2. Select a request to a same-host API.
3. Inspect Request Headers or the Cookies tab.
4. Check whether the browser attached the cookie and whether any blocked reasons are reported.

Do not share screenshots containing cookie values or session IDs. If saving evidence is needed, redact all sensitive values.

### Step 3 — Test `HttpOnly`

In the page's Console:

```js
console.log(document.cookie);
```

Cookies with `HttpOnly` do not appear in the output. DevTools Application/Storage may still display the cookie for inspection/debugging purposes; do not confuse that with page JavaScript access.

### Step 4 — Test `SameSite` and cross-site behavior

In a lab environment, use a test page on another site to send requests to the application. Observe:

- Whether the cookie is sent.
- Whether `SameSite` is `Strict`, `Lax`, or `None`.
- Whether the request is a top-level navigation or subresource/fetch.
- Whether the browser blocks third-party cookies or partitions cookies.

Results may vary by browser and privacy policy. Do not alter production cookies just to run experiments.

### Step 5 — Verify logout and session revocation

1. Log in and note the test session without copying secret values.
2. Log out.
3. Verify the cookie-deletion response has the right scope.
4. Resend a test request from the browser; the server must reject the old session even if the cookie is restored or an old copy remains.

The critical check is that **the server no longer accepts the old session**, not merely that the cookie disappears from the Application tab.

## 12. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Session cookie missing `Secure` | Could be sent over HTTP under certain conditions | Enforce HTTPS and `Secure` |
| Missing `HttpOnly` | Scripts can read the session ID directly | Enable `HttpOnly`, and fix XSS |
| Using `SameSite=None` without `Secure` | Modern browsers typically reject the cookie | Use `SameSite=None; Secure` only when cross-site is truly required |
| Cookie `Domain` too broad | Increases risk from subdomains and cookie tossing | Prefer host-only or `__Host-` |
| Not rotating session ID after login | Session fixation | Generate a new ID and revoke the prior ID |
| Only deleting the cookie on logout | Old session ID can still be replayed | Revoke server-side and delete the cookie |
| Session has no idle/absolute expiry | Exposed sessions can be used for too long | Enforce timeouts server-side |
| Putting session ID in URLs | Exposed via history, logs, referrer | Transmit only via appropriate cookie/header |
| Treating `SameSite` as the sole CSRF defense | Certain same-site/cross-site requests can still have effects | Tokens, `Origin` checks, Fetch Metadata, and server authorization |
| Believing `HttpOnly` stops all XSS impact | Scripts can still call APIs using the active session | Defend against XSS and restrict sensitive actions |

## 13. Session cookie protection checklist

- Generate session IDs with a CSPRNG, sufficient entropy, and no personal data.
- Set cookies over HTTPS with `Secure`.
- Enable `HttpOnly` for session IDs.
- Choose `SameSite` according to business flows; avoid `None` unless cross-site is needed.
- Prefer host-only cookies; consider `__Host-` with `Path=/` and no `Domain`.
- Do not treat `Path` or ports as security boundaries.
- Rotate session IDs after login, privilege elevation, and re-authentication.
- Enforce idle timeout and absolute timeout on the server.
- Revoke sessions server-side upon logout, password change, device revocation, or risk detection per policy.
- Protect state-changing endpoints with CSRF tokens and authorization checks.
- Defend against XSS using encoding, CSP, Trusted Types, and safe DOM APIs.
- Never log session IDs or cookie values in logs, URLs, analytics, or tickets.
- Verify live cookies in DevTools and test across target browsers.

## 14. Self-check questions

1. How does a browser-session cookie differ from a login session? Why does a browser-session cookie not determine server-side session lifetime?
2. Why must a session ID be generated by a CSPRNG and never placed in a URL?
3. What does `HttpOnly` prevent and what does it fail to prevent when an application has XSS?
4. How does a host-only cookie differ from a `Domain` cookie?
5. Why is `Path=/admin` not a security boundary between an admin app and a shop app on the same host?
6. Which attributes does `__Host-` require?
7. When does session fixation happen and why must the ID rotate after login?
8. Why must logout revoke the session server-side?
9. Why does `SameSite` not replace CSRF tokens?
10. Which two risks do idle timeout and absolute timeout address?

**Key takeaway:** A session cookie typically carries a random session ID for the browser to send back to the server. Cookies need to be constrained with `Secure`, `HttpOnly`, `SameSite`, and an appropriate host scope; `__Host-` is a strong option for host-only cookies. Yet session protection also relies on the server lifecycle: secure ID generation, rotation after login/privilege elevation, timeouts, logout/revocation, and authorization checks. Cookie flags reduce transport and access risks, while XSS defenses, CSRF protection, and server-side verification remain essential to protect user sessions.
