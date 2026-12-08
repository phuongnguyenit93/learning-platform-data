# Session identifier

A **session identifier (session ID)** is a random identifying value that the browser sends back in subsequent requests so the server can recognize requests belonging to the same working session. In a server-side session model, the browser holds the session ID (typically in a cookie), while the server holds session state such as the authenticated user, creation time, last active time, and data needed for the session.

A session ID is typically a **bearer credential**: anyone who obtains a valid value can attempt to use the corresponding session. Therefore, it must be unpredictable, transmitted over a secure channel, kept out of URLs and logs, and revoked when the session ends or a security event occurs. A session ID is not a user ID, not a password, and should not contain directly readable business data.

This lesson belongs to the **Browser Sessions** chapter in the **Browser Security** module (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`). It analyzes the boundaries between browser, origin, cookies, and web applications, connecting session identifiers to Same-Origin Policy, CORS, cookies, XSS, CSRF, and browser protection mechanisms.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain how a session ID links stateless HTTP requests into a single working session.
2. Distinguish between a session ID, user ID, password, CSRF token, and access token.
3. Design high-entropy session IDs using a cryptographically secure pseudorandom number generator (CSPRNG).
4. Describe how the browser stores and sends a session ID via cookies, along with the roles of `Secure`, `HttpOnly`, `SameSite`, and `Path`.
5. Prevent session fixation by generating a new session ID after login and upon privilege elevation.
6. Design timeouts, logout, session revocation, and incident handling for session ID exposure.
7. Analyze the relationship between session cookies, XSS, CSRF, and origin/site policies.
8. Practice creating, validating, rotating, and invalidating session IDs in Node.js.

## 2. Why do applications need session identifiers?

HTTP is fundamentally stateless between two requests. Each request is independent at the protocol level; the server does not automatically know whether the next request comes from the same logged-in user or a different client.

For example, when a user logs in and then opens an orders page:

1. The browser sends authentication credentials to the server over HTTPS.
2. The server verifies the login credentials.
3. The server creates a session record and a random session ID.
4. The server returns the session ID to the browser, typically via `Set-Cookie`.
5. The browser stores the cookie and automatically sends it back on matching requests.
6. The server looks up the session ID, finds the session record, and identifies the session associated with the user.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant S as Application server
    participant DB as Session store
    U->>B: Enter login credentials
    B->>S: POST /login over HTTPS
    S->>S: Verify credentials
    S->>DB: Create session record
    DB-->>S: Persist session state
    S-->>B: 200 OK + Set-Cookie: new session ID
    B->>B: Store cookie per attributes
    B->>S: GET /account + Cookie
    S->>DB: Look up session ID
    DB-->>S: Session belongs to authenticated user
    S-->>B: 200 OK + account content
```

The session ID is the key the server uses to look up session state; **actual permission and state data are managed on the server**. The browser only holds the identifier to send back.

### 2.1. Example server-side session record

A session record might include:

| Field | Meaning |
| --- | --- |
| `sessionKeyHash` | Hash of the session ID used as the lookup key |
| `userId` | User bound to the session |
| `createdAt` | Session creation timestamp |
| `lastSeenAt` | Timestamp of the most recent valid activity |
| `expiresAt` | Absolute expiration timestamp |
| `authenticationLevel` | Authentication level, e.g., whether MFA was completed |
| `revokedAt` | Timestamp when the session was revoked, if applicable |

There is no need to embed the full user profile, password, payment details, or sensitive permissions inside the session ID. Necessary data can be stored in the session store or retrieved from the identity management system according to policy.

## 3. How does a session ID differ from other identifiers?

| Value | Purpose | Is it a secret? | Role |
| --- | --- | --- | --- |
| **User ID** | Identifies an account/user | Usually not an authentication secret | Indicates which entity is being referenced |
| **Session ID** | References a server-created session | **Yes**; typically a bearer credential | Proves the client holds a valid session value |
| **Password** | Secret used to authenticate the user | **Yes** | Used at login; should not be resent on every request |
| **CSRF token** | Proves a state-changing request comes from an authorized app flow | Needs protection by design; does not replace a session | Supplements protection against forged requests when the browser auto-sends cookies |
| **Access token** | Credential granting API access per scope/audience/lifetime | **Yes** | Can be an opaque token or a self-contained token such as a JWT |
| **Refresh token** | Credential used to obtain a new access token | **Yes**, often long-lived and high-risk | Maintains login under token-issuance architectures |

Session IDs and user IDs must never be used interchangeably. If a cookie contains `user_id=42` and the server trusts that value to grant access, a user could edit the cookie to another ID. A random session ID must be looked up on the server; the server itself determines which user is bound to the session.

### 3.1. A session ID is a bearer credential

In the session cookie model, anyone who sends a still-valid session ID can be treated by the server as using that session, unless additional verification mechanisms exist. Consequently, leaking a session ID can be equivalent to leaking access to the authenticated session.

Common leak sources:

- URLs, query strings, or fragments saved in browser history, server/proxy logs, analytics, and `Referer`.
- Request/response logs, debug logs, crash reports, or monitoring tools capturing cookies/headers.
- Malicious JavaScript via XSS reading cookies lacking `HttpOnly`, or acting on the user's behalf even when `HttpOnly` is set.
- Shared computers, malicious extensions, malware, backups, or screenshots.
- Unencrypted connections, misconfigured TLS, or endpoints allowing downgrade.

Never put a session ID in a URL:

```text
Unsafe:
https://app.example.com/account?session_id=abc123

Better design:
Set-Cookie: __Host-session=<opaque-random-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Cookies must also be protected from logs: never write full `Cookie` or `Set-Cookie` values into application logs, reverse proxies, APM tools, or support systems.

## 4. Generating secure session IDs

### 4.1. Use a CSPRNG

A session ID must be generated using a **cryptographically secure pseudorandom number generator (CSPRNG)**. Do not use:

- `Math.random()` in JavaScript.
- Timestamps, sequential counters, or database IDs as session IDs.
- User IDs, emails, usernames, or guessable data.
- Hashes of predictable data such as user ID + time.
- UUIDs/random IDs from libraries with unclear entropy sources or no CSPRNG guarantee.

Node.js example:

```js
import { randomBytes } from 'node:crypto';

const sessionId = randomBytes(32).toString('base64url');
console.log(sessionId);
```

`randomBytes(32)` generates 32 random bytes, corresponding to **256 bits of entropy** if the OS randomness source functions properly. `base64url` encodes the value for safer cookie representation compared to strings containing special delimiter characters.

OWASP recommends at least 64 bits of entropy for custom session IDs; in new designs, 128 bits or more is a strong practical choice. Thirty-two random bytes provide an even wider safety margin. String length alone does not prove entropy: a long ID derived from a timestamp remains predictable.

### 4.2. Session IDs must be opaque

A session ID should be a random string carrying no business meaning. For example:

```text
Avoid:
session=user-42-admin
session=alice-2026-11-22
session=role_admin_42

Use instead:
session=<CSPRNG random string>
```

The server maintains the session ID → session record mapping. Do not encode a user ID or role into a cookie and trust its contents without proper cryptographic integrity verification. Even when using signed tokens, understand signature verification, audience, expiration, rotation, and revocation clearly.

### 4.3. Should session IDs be stored hashed on the server?

A defensive option is storing a **hash of the session ID** in the session store rather than the raw ID:

1. The browser receives the raw session ID.
2. The server computes the SHA-256 hash of the received value.
3. The server looks up the session record by that hash.
4. The database stores only the hash; if the session store data is read without authorization, an attacker does not immediately obtain raw bearer values from that column.

When the session ID has high entropy, a standard hash like SHA-256 is appropriate for lookups; this is not a weak-password scenario requiring slow password hashing. Hashing in storage does not protect if an attacker compromises the application, captures raw cookies from requests, or executes code on the server.

## 5. Browser storage of session IDs in cookies

In traditional web applications, the session ID is typically returned via a response header:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<opaque-random-value>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

Attributes:

| Attribute | Role | Notes |
| --- | --- | --- |
| `Secure` | Sends the cookie only over secure connections per browser rules | Production must use HTTPS |
| `HttpOnly` | Prevents JavaScript from reading the cookie via `document.cookie` | Does not prevent XSS from sending requests within the session |
| `SameSite=Lax` | Restricts cookies in certain cross-site contexts | Choose `Lax`/`Strict`/`None` per product flows; does not replace CSRF tokens in all scenarios |
| `Path=/` | Allows sending the cookie to all paths on the matching host | Not a security boundary |
| No `Domain` | Creates a host-only cookie | Prevents the cookie from being sent to other subdomains |
| `__Host-` prefix | Enforces `Secure`, `Path=/`, and no `Domain` in supporting browsers | Helps reduce the risk of cookie domain scope expansion |

### 5.1. Why not store session IDs in localStorage?

`localStorage` allows same-origin JavaScript to read its data. If an application suffers from XSS, a malicious script can read a session token stored there and exfiltrate it. An `HttpOnly` cookie reduces the likelihood of direct JavaScript theft of the session ID.

However, cookies are automatically attached by the browser to matching requests, creating **CSRF** risk. Choosing `HttpOnly` cookies does not eliminate XSS: a malicious script can still perform actions in the active session and read data the application is permitted to access.

No client-side storage mechanism solves every risk by itself. Define the threat model and protect against XSS, CSRF, API authorization flaws, and session lifecycle gaps.

### 5.2. Cookies are not a session store

A cookie carries only the session identifier. Session state, identity, permissions, and lifetime must be managed on the server. If the browser modifies the cookie to another string, the server must reject it because no valid session record matches.

Do not send permission data or PII inside the session ID. Do not treat a cookie's presence as sole proof that an account still has access; the account may have been locked, its role may have changed, or the session may have been revoked.

## 6. Session fixation and rotation

**Session fixation** occurs when an attacker forces or tricks a victim into using a session ID that the attacker already knows or can predict. The victim logs in and the server keeps using the same ID; the attacker then uses that ID to access the authenticated session.

### Risk flow

```mermaid
sequenceDiagram
    participant A as Attacker
    participant V as Victim browser
    participant S as Server
    A->>V: Cause victim to use known session ID
    V->>S: POST /login + old session ID
    S->>S: Authenticate but keep old ID
    S-->>V: Login succeeds, ID unchanged
    A->>S: Request with known ID
    S-->>A: Recognized as authenticated session
```

### Defense: generate a new ID after login

After successful authentication, the server must **rotate the session ID**:

1. Verify credentials/MFA.
2. Revoke or delete the pre-authentication session ID.
3. Generate a new session ID using a CSPRNG.
4. Bind the new session to the authenticated identity.
5. Send the new cookie via `Set-Cookie`.
6. Reject the old session ID if it is reused.

Rotate the session ID when:

- Login succeeds.
- The user completes MFA or raises authentication assurance.
- Privileges change or the user enters an administrative area.
- A sensitive event changes the session's trust level.

Do not rotate only on initial login and keep that ID forever. Re-evaluate authentication boundaries and privilege escalation points.

### 6.1. Design flaw example for fixation

```js
// Wrong: keeping an untrusted pre-login ID.
const sessionId = getSessionIdFromCookie(request);
sessions.set(sessionId, { userId: authenticatedUser.id });
setSessionCookie(response, sessionId);
```

Correct pattern in principle:

```js
// After successful authentication:
const oldSessionId = getSessionIdFromCookie(request);
if (oldSessionId) {
  await revokeSession(oldSessionId);
}

const newSessionId = randomBytes(32).toString('base64url');
await createSession(newSessionId, authenticatedUser.id);
setSessionCookie(response, newSessionId);
```

This snippet illustrates the flow only. Real systems must handle atomicity, distributed session stores, mid-step failures, cookie scope, and consistent invalidation of old sessions.

## 7. Expiration, logout, and session revocation

A session needs at least two time limits:

- **Idle timeout:** revokes the session if inactive for a specified duration.
- **Absolute timeout:** revokes the session after a maximum total time since creation, even if the user remains active.

Policy examples (adjust according to risk level):

| Session type | Reference idle timeout | Reference absolute timeout |
| --- | --- | --- |
| Standard content application | 15–30 minutes | 8–24 hours |
| Administrative application | 5–15 minutes | 4–8 hours |
| Sensitive financial operations | Shorter; may require re-authentication | Per business and regulatory policy |

These are design examples, not mandatory values for every application. Consider user experience, risk, and compliance requirements.

### 7.1. Logout must revoke on the server

Logout is not just deleting a cookie in the browser. The server must delete or mark the session record as revoked, then send an expired cookie:

```http
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store
```

Cookie deletion must match the name, host/domain, and `Path` of the original cookie. If only the cookie is deleted while the session record remains, a copy of the session ID on another device can still work.

### 7.2. Revocation on security events

The server may revoke one or more sessions when:

- The user changes or resets their password.
- The user disables their account or an administrator locks the account.
- Session ID exposure, anomalous login, or credential compromise is detected.
- The user selects "log out of all devices".
- Access permissions or authentication assurance levels change.

Some applications store a list of sessions per user for device management and per-session revocation. If using stateless self-contained JWTs without server state, immediate revocation is more complex and typically requires a denylist, versioning, or short token lifetimes combined with refresh token rotation.

## 8. Session identifiers, XSS, and CSRF

Session IDs are commonly held in cookies, requiring analysis of two distinct attack vectors.

### 8.1. XSS: stealing or using the session

If a cookie lacks `HttpOnly`, injected XSS scripts can read `document.cookie` and exfiltrate the session ID. `HttpOnly` reduces direct cookie reading:

```http
Set-Cookie: __Host-session=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

However, `HttpOnly` does not make XSS harmless. Malicious scripts still execute in the valid origin and can:

- Send `fetch`/POST requests to APIs under the same session.
- Read DOM contents and responses that the origin is allowed to read.
- Modify data with the user's permissions.

XSS defense still requires context-aware output encoding, safe DOM APIs, HTML sanitization when needed, CSP, and appropriate Trusted Types. Never pass untrusted data into `innerHTML`.

### 8.2. CSRF: the browser automatically sends cookies

Browsers automatically attach cookies to matching requests. A malicious website can try to make the browser send a request to a logged-in application. If the server checks only the session cookie without verifying intent, unauthorized actions can occur.

Defenses:

1. A CSRF token bound to the session or an equivalent anti-CSRF mechanism.
2. Appropriate `SameSite` cookie attribute (`Lax`/`Strict` where possible).
3. Policy-based `Origin`/`Referer` and Fetch Metadata checks.
4. Never use GET for state changes.
5. Server-side authentication and authorization; optionally require re-authentication for sensitive operations.

**CORS does not replace CSRF defense.** A request can be sent and processed even when the browser blocks scripts from another origin from reading the response. A valid session ID only proves the request carries a session; it does not prove the user intentionally initiated the action.

## 9. Session cookies and origin/site

Session cookies are governed by multiple boundaries:

| Concept | Role |
| --- | --- |
| Origin | Determines many DOM/storage read permissions and CORS rules |
| Site | Used in `SameSite` policies and some anti-tracking mechanisms |
| Host-only / Domain | Determines which hosts can receive the cookie |
| Path | Filters which request paths receive the cookie |
| Secure | Restricts the cookie to secure connections |
| HttpOnly | Restricts JavaScript from directly reading the cookie |

Two subdomains like `app.example.com` and `api.example.com` can be cross-origin yet same-site. A host-only cookie for `api.example.com` is not automatically sent to `app.example.com`; the browser can send the cookie to the API when the frontend uses `credentials: 'include'`, provided cookie and CORS policies align.

Do not use a broad `Domain` cookie solely to share sessions across all subdomains unless truly necessary. A less-trusted same-site subdomain can introduce CSRF and cookie injection risks; separating hosts/origins, using host-only cookies, and validating `Origin`/CSRF tokens help reduce risk.

## 10. Do stateless tokens replace session IDs?

Some architectures use an **access token** (e.g., JWT) instead of a server-looked-up session ID. The two models differ:

| Criterion | Opaque session ID | Self-contained access token |
| --- | --- | --- |
| Client-held content | Meaningless random string | Signed claims, readable if not encrypted |
| State | Server looks up session store | Server verifies signature/claims; may not query store |
| Revocation | Delete/revoke session record | Harder to revoke immediately without denylist/versioning or short lifetime |
| Permission updates | Server-side session state can be updated | Already-issued claims typically do not update automatically |
| Exposure | Anyone holding a valid ID can use the session | Anyone holding a valid bearer token can use it per scope/audience |
| CSRF | Requires CSRF protection if cookie is auto-sent | If stored in an auto-sent cookie, CSRF still applies; if JS attaches an `Authorization` header, CSRF risk differs while XSS token theft risk increases |

JWTs are not automatically more secure than session IDs. Choose the model based on revocation needs, cross-service sharing, operational requirements, client storage, and threat model. Do not roll custom token formats or skip verifying audience, issuer, expiry, and signature.

## 11. Practice: creating, rotating, and revoking session IDs with Node.js

This exercise uses **Node.js 18 or later**, with no external packages required. The server uses an in-memory session store for easy observation; data is lost on restart. The login endpoint only **simulates successful authentication**, does not verify a username/password, and must never be used as a real login system.

### 11.1. Create the server

Create `session-demo.mjs` in a dedicated practice directory:

```js
import { createServer } from 'node:http';
import { randomBytes, createHash } from 'node:crypto';

const sessions = new Map();
const IDLE_TIMEOUT_MS = 15 * 60 * 1000;
const ABSOLUTE_TIMEOUT_MS = 8 * 60 * 60 * 1000;
const COOKIE_NAME = 'demo_session';

function digest(sessionId) {
  return createHash('sha256').update(sessionId).digest('hex');
}

function readCookie(req, name) {
  const header = req.headers.cookie || '';
  for (const part of header.split(';')) {
    const index = part.indexOf('=');
    if (index < 0) continue;
    const key = part.slice(0, index).trim();
    const value = part.slice(index + 1).trim();
    if (key === name) return value;
  }
  return null;
}

function setSessionCookie(res, sessionId) {
  // Localhost HTTP demo: no Secure flag. Production must use HTTPS + Secure.
  res.setHeader('Set-Cookie',
    COOKIE_NAME + '=' + sessionId +
    '; Path=/; HttpOnly; SameSite=Lax; Max-Age=28800');
}

function clearSessionCookie(res) {
  res.setHeader('Set-Cookie',
    COOKIE_NAME + '=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0');
}

function revokeSession(sessionId) {
  if (sessionId) sessions.delete(digest(sessionId));
}

function createSession(userId) {
  const sessionId = randomBytes(32).toString('base64url');
  const now = Date.now();
  sessions.set(digest(sessionId), {
    userId,
    createdAt: now,
    lastSeenAt: now,
  });
  return sessionId;
}

function getSession(req) {
  const sessionId = readCookie(req, COOKIE_NAME);
  if (!sessionId || !/^[A-Za-z0-9_-]{43}$/.test(sessionId)) return null;

  const key = digest(sessionId);
  const session = sessions.get(key);
  if (!session) return null;

  const now = Date.now();
  const idleExpired = now - session.lastSeenAt > IDLE_TIMEOUT_MS;
  const absoluteExpired = now - session.createdAt > ABSOLUTE_TIMEOUT_MS;
  if (idleExpired || absoluteExpired) {
    sessions.delete(key);
    return null;
  }

  session.lastSeenAt = now;
  return { sessionId, session };
}

function sendJson(res, status, data) {
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
  });
  res.end(JSON.stringify(data));
}

const html = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Session identifier demo</title></head>
<body>
  <h1>Session identifier</h1>
  <button id="login">Simulate login</button>
  <button id="me">Check session</button>
  <button id="logout">Logout</button>
  <pre id="output"></pre>
  <script>
    const output = document.querySelector('#output');
    async function call(path, method = 'GET') {
      const response = await fetch(path, { method });
      const body = await response.json();
      output.textContent += method + ' ' + path + ': HTTP ' +
        response.status + ' ' + JSON.stringify(body) + '\\n';
    }
    document.querySelector('#login').onclick = () => call('/login', 'POST');
    document.querySelector('#me').onclick = () => call('/me');
    document.querySelector('#logout').onclick = () => call('/logout', 'POST');
  </script>
</body>
</html>`;

createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost');

  if (req.method === 'GET' && url.pathname === '/') {
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    res.end(html);
    return;
  }

  if (req.method === 'POST' && url.pathname === '/login') {
    // DEMO ONLY: assume credential verification has succeeded.
    // Always revoke old ID and issue new ID after auth to demonstrate rotation.
    const oldId = readCookie(req, COOKIE_NAME);
    revokeSession(oldId);
    const newId = createSession('demo-user-1');
    setSessionCookie(res, newId);
    sendJson(res, 200, { authenticated: true, message: 'Session ID rotated' });
    return;
  }

  if (req.method === 'GET' && url.pathname === '/me') {
    const result = getSession(req);
    if (!result) {
      sendJson(res, 401, { authenticated: false });
      return;
    }
    sendJson(res, 200, {
      authenticated: true,
      userId: result.session.userId,
      createdAt: new Date(result.session.createdAt).toISOString(),
    });
    return;
  }

  if (req.method === 'POST' && url.pathname === '/logout') {
    const sessionId = readCookie(req, COOKIE_NAME);
    revokeSession(sessionId);
    clearSessionCookie(res);
    sendJson(res, 200, { loggedOut: true });
    return;
  }

  sendJson(res, 404, { error: 'Not found' });
}).listen(3000, () => {
  console.log('Open http://localhost:3000');
});
```

### 11.2. Run and verify

Run:

```bash
node session-demo.mjs
```

Open `http://localhost:3000`, then open DevTools:

1. Click **Check session** before logging in: the server returns `401`.
2. Click **Simulate login**: the server generates a random session ID and returns `Set-Cookie`.
3. Click **Check session**: the server looks up the session store and returns `200` with the demo `userId`.
4. Open **Application/Storage → Cookies → localhost** to observe the `demo_session` cookie. Because the cookie is `HttpOnly`, JavaScript cannot read its value via `document.cookie`.
5. Click **Logout**: the server deletes the session record and sets `Max-Age=0` on the cookie.
6. Click **Check session** again: the server returns `401`.

In Network, verify that the `POST /login` response includes `Set-Cookie` and the `GET /me` request includes `Cookie`. Do not copy session ID values into chat, issues, screenshots, or shared logs.

### 11.3. Observing rotation

In DevTools → Application/Cookies, note that the cookie is set after clicking login. If you log in again, the server revokes the old ID and issues a new ID. The old session ID no longer maps to a session record and is rejected.

In production, do not log the old and new IDs for comparison. You may log a non-sensitive correlation ID or simply log a `session_rotated` event alongside the controlled user ID.

### 11.4. Demo limitations

- The `POST /login` endpoint simulates successful authentication; it does not accept or verify passwords. Never deploy this pattern in production.
- The session store is an in-memory `Map`, not shared across processes, and loses data when the server restarts. Production requires an appropriate session store with TTL, revocation capability, and concurrency handling.
- The demo cookie lacks `Secure` because it runs over localhost HTTP. Production must use HTTPS and `Secure` cookies; consider the `__Host-` prefix with `Path=/` and no `Domain`.
- The demo does not implement CSRF tokens. Real applications must protect `POST /logout` and all state-changing operations with CSRF tokens or equivalent mechanisms, `SameSite`, and appropriate `Origin`/Fetch Metadata validation.
- The demo does not implement rate limiting, re-authentication, MFA, or anomalous login detection.

## 12. Production session ID design checklist

1. **Generate IDs with a CSPRNG:** use sufficient entropy, e.g., 32 random bytes; never use timestamps or user IDs.
2. **Keep IDs opaque:** do not embed email, role, user ID, or sensitive data into cookie values.
3. **Transmit over HTTPS:** use `Secure`, `HttpOnly`, and appropriate `SameSite`; consider host-only and the `__Host-` prefix.
4. **Never put IDs in URLs:** exclude them from query parameters, fragments, redirect parameters, logs, and analytics.
5. **Rotate at the right moments:** login, MFA completion, privilege elevation, or trust-level changes.
6. **Manage timeouts:** enforce idle and absolute timeouts on the server; do not rely solely on browser cookie expiration.
7. **Server-side revocation:** logout, password reset, account lock, token exposure incidents, and log-out-all-devices.
8. **Protect the session store:** restrict access, encrypt sensitive data where appropriate, consider storing hashed IDs, and never log raw cookies.
9. **Defend against XSS and CSRF:** `HttpOnly` does not replace XSS defense; `SameSite` does not replace full CSRF defense.
10. **Enforce server-side authorization:** a valid session does not mean every action is permitted.
11. **Control caching:** do not cache sensitive session pages or responses; use appropriate `Cache-Control` such as `no-store` for private content.
12. **Monitor without leaking secrets:** log creation/rotation/revocation/timeout using events and correlation IDs, never session values.

## 13. Misconceptions to avoid

| Misconception | Correct understanding |
| --- | --- |
| "A session ID is the same as a user ID." | A session ID is a random value referencing a session; the server maps it to a user ID. |
| "Longer IDs are always more secure." | Security depends on entropy and CSPRNG; a long string derived from a timestamp is still guessable. |
| "`HttpOnly` makes it impossible for XSS to abuse the session." | `HttpOnly` prevents direct cookie reading, but XSS can still send requests within the session. |
| "`SameSite` solves all CSRF." | `SameSite` is one layer; same-site subdomains, login flows, and token/`Origin` validation must be considered. |
| "Changing the cookie in the browser is logout." | The session record must be revoked on the server; the cookie is just a client-side copy of the credential. |
| "Session IDs don't need to change after login." | Rotate after authentication and privilege elevation to prevent session fixation. |
| "Putting the session ID in the URL is convenient for mobile." | URLs leak easily via history, logs, analytics, screenshots, and `Referer`; use cookies or an appropriate `Authorization` header. |
| "JWTs don't need lifecycle management." | Tokens still need expiry, rotation, revocation, and leak protection; stateless does not mean free of security state. |
| "A valid session grants access to every API." | The server must verify authorization and resource ownership on every request. |

## 14. Self-assessment questions

**Question 1.** Why should a session ID be generated using a CSPRNG instead of a timestamp or `Math.random()`?

**Suggested answer:** A session ID is a bearer credential. Attackers must not be able to predict or brute-force the value easily; a CSPRNG provides unpredictable entropy suitable for authentication secrets.

**Question 2.** Why must the server generate a new session ID after a user logs in successfully?

**Suggested answer:** To invalidate any pre-authentication ID and prevent session fixation, where an attacker tries to make the victim use an ID the attacker already knows.

**Question 3.** Does an `HttpOnly` cookie eliminate XSS?

**Suggested answer:** No. JavaScript cannot read the cookie directly, but an XSS script can still perform API actions within the session and read data accessible to the origin.

**Question 4.** Why must logout delete/revoke the session record on the server?

**Suggested answer:** The cookie may have been copied to another device. If the server only clears the cookie in the current browser, the copied ID can still be used to access the session.

**Question 5.** Session cookies are automatically sent by the browser. What risk must be addressed?

**Suggested answer:** CSRF. It requires CSRF tokens or equivalent mechanisms, `SameSite`, `Origin`/Fetch Metadata validation, and server-side authorization.

**Question 6.** What is the purpose of storing the SHA-256 hash of a session ID in the database?

**Suggested answer:** If the database is read without authorization, an attacker does not directly obtain raw bearer IDs from the session table. This is defense in depth; it does not protect if raw IDs are captured from requests, the browser, or a running server.

**Question 7.** How do idle timeout and absolute timeout differ?

**Suggested answer:** Idle timeout measures inactivity duration; absolute timeout caps the total session age from creation even if the user remains continuously active.

## References

- OWASP — [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).
- OWASP — [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).
- MDN — [Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies), [Set-Cookie header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie).
- Node.js — [Crypto: randomBytes()](https://nodejs.org/api/crypto.html#cryptorandombytessize-callback), [Crypto: createHash()](https://nodejs.org/api/crypto.html#cryptocreatehashalgorithm-options).
- RFC 6265 — [HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265).
