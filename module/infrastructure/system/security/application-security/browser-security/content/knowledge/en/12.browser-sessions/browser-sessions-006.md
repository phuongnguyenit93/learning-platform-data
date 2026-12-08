# Session invalidation: revoking login sessions on the browser and server

## 1. What is session invalidation?

**Session invalidation** is the process of making a login session or application session no longer accepted. After a session is invalidated, subsequent requests using the old session identifier must be rejected by the server, even if the browser still holds a cookie containing that identifier.

A web session typically has two sides:

- **Browser side:** the cookie or credential that the browser sends in requests, usually a random session ID.
- **Server side:** the session record or state linking the session ID to a user, lifetime, permissions, authentication status, and session management metadata.

Therefore, deleting a cookie and invalidating a session are two distinct operations. Deleting a cookie stops the browser from sending the credential on subsequent requests. Revoking on the server is what renders the old credential invalid. A previously copied session ID can still be used from another device if the server has not revoked it.

This article belongs to the **Browser Sessions** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. It focuses on session lifecycle, logout, expiration, revoking single or all sessions, cookie handling, race conditions, and stateful/stateless session architectures. This forms the foundation for protecting authentication, cookies, SOP/CORS, and defending against CSRF, XSS, and session hijacking.

After this lesson, you will be able to:

- Distinguish session invalidation, cookie deletion, session expiration, and token expiration.
- Describe a secure logout workflow across both browser and server.
- Revoke a single session, all sessions of a user, or sessions showing signs of compromise.
- Design idle timeouts, absolute timeouts, rotation, and revocation.
- Understand revocation limitations of JWT/stateless access tokens and the role of refresh-token rotation.
- Analyze race conditions, caches, multiple tabs, and multiple server instances.
- Verify post-logout behavior using DevTools and real requests.

## 2. How do sessions work?

HTTP does not automatically maintain login state between requests. Applications typically use a random session identifier to link the current request to session state stored on the server.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Application
    participant S as Session Store

    B->>A: POST /login + credentials
    A->>S: Create new session ID
    S-->>A: Session active
    A-->>B: Set-Cookie: session=opaque-id
    B->>A: GET /account + Cookie
    A->>S: Look up session ID
    S-->>A: Active + user + expiry
    A-->>B: 200 OK /account
```

The server must validate the session on every sensitive request. Never check only that a cookie exists or has a valid format. A session ID is a bearer credential: anyone possessing a valid value can attempt to use it as the user's session.

### 2.1. States of a session

A session lifecycle can be modeled with states:

| State | Meaning | Requests using the session ID |
|---|---|---|
| Created | Just created, authentication not yet complete if the flow has intermediate steps | Permitted only per the defined flow |
| Active | Authenticated and still valid | May be accepted after checks |
| Expired | Exceeded idle timeout or absolute timeout | Must be rejected |
| Revoked | Logged out, revoked, or invalidated due to risk | Must be rejected |
| Rotated | Old ID replaced by a new ID | Old ID must be rejected per policy |
| Compromised | Signs of exposure or hijacking | Must be revoked and handled as an incident |

This is an illustrative business model; a system may represent state via `revoked_at`, `expires_at`, `version`, or deleting the session record. What matters is that acceptance decisions are controlled by the server.

## 3. Invalidating a session vs. deleting a cookie

### 3.1. Deleting only the cookie does not revoke the session

Suppose the browser holds:

```http
Cookie: __Host-session=SESSION_ABC
```

The user clicks Logout. If the server only returns:

```http
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

the browser deletes the matching cookie. However, if session `SESSION_ABC` remains in the session store, a stolen cookie copy or one stored on another device can still be used.

**Conclusion:** deleting a cookie is a browser-side operation; invalidating a session is a server-side operation. Secure logout typically requires both.

### 3.2. Invalidating only on the server without deleting the cookie is also incomplete

If the server marks the session ID as revoked without deleting the cookie, the browser continues sending the old cookie on requests. The server must reject them, yet users can encounter repeated errors and useless cookies linger in storage.

Therefore, logout should:

1. Identify the current session from the credential.
2. Revoke or delete the session on the server.
3. Clear the cookie via `Set-Cookie` with matching name and scope.
4. Return a response without sensitive data and with an appropriate cache policy.
5. Transition the UI to the logged-out state.

### 3.3. Comparison table

| Operation | Executed on | Effect | What it does not guarantee |
|---|---|---|---|
| Cookie deletion | Browser via expired `Set-Cookie` | Browser stops sending matching cookie | Does not invalidate credential copies elsewhere |
| Server session invalidation | Session store or server auth layer | Requests using old session ID are rejected | Does not automatically clear the cookie in the browser |
| Cookie expiration | Browser per `Expires`/`Max-Age` | Browser stops sending cookie after deadline | Does not guarantee the server expired the session |
| Session expiration | Server per idle/absolute timeout | Server rejects overdue session | Does not automatically clear the cookie on the client |
| Refresh token revocation | Authorization server/token store | Old refresh token cannot obtain new access tokens | Already-issued access tokens may remain valid until expiry without revocation checks |
| Client cache clearing | App/service worker/browser cache via respective mechanisms | Reduces chance of displaying stale data on device | Does not replace server-side authorization |

## 4. Secure logout workflow

### 4.1. Standard logout flow

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as Application
    participant S as Session Store

    U->>B: Click Logout
    B->>A: POST /logout + Cookie + CSRF token
    A->>A: Verify request and session
    A->>S: Invalidate session ID
    S-->>A: Revoked / deleted
    A-->>B: Expired Set-Cookie + Cache-Control
    B->>B: Delete cookie and update UI
    B->>A: Subsequent request with old ID (if copy remains)
    A->>S: Look up session
    S-->>A: Revoked / not found
    A-->>B: 401 or redirect to login page
```

The server must revoke the session before reporting logout success. If the session store fails or revocation does not succeed, do not return a response implying the session was fully revoked. Return a controlled error and log the incident without recording raw session IDs or cookies.

### 4.2. Logout should be POST and CSRF-protected

Logout changes session state, so it should use `POST` or another unsafe method with CSRF protection rather than `GET`.

If a logout endpoint uses only `GET`, another website could navigate the browser to that URL and force an unintended logout. While often an availability/UX issue, logout CSRF can also be combined with login CSRF or multi-step workflows to cause confusion.

Logout can be protected with CSRF tokens, `Origin`/`Referer` checks, and Fetch Metadata per application architecture. `SameSite` cookies help reduce some cross-site requests but are not a standalone defense, especially with same-site sibling subdomains.

### 4.3. Cookie deletion must match the issued scope

Suppose the cookie was issued as:

```http
Set-Cookie: __Host-session=abc; Path=/; Secure; HttpOnly; SameSite=Lax
```

The logout response should delete the cookie using the same name and corresponding scope attributes:

```http
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

For host-only cookies, omit `Domain` in the deletion header. For legacy cookies with a different `Domain` or `Path`, issue the deletion header with the original scope. Duplicate cookie names across multiple `Path`/`Domain` scopes may require separate deletions.

The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` in supporting browsers. A cookie named `__Host-` cannot be deleted if the deletion header violates prefix requirements.

## 5. Invalidating one session or all sessions?

Applications can allow users to log out of the current device, log out of other devices, or revoke all sessions.

### 5.1. Revoking the current session

During standard logout, the server retrieves the current session from the authenticated cookie, revokes that session ID in the store, and deletes the cookie on the active browser.

Never accept a session ID to revoke from a client-submitted body and trust it directly. The server must identify the session from the authenticated request and verify ownership.

### 5.2. Revoking all sessions of a user

Certain events require invalidating multiple sessions:

- User selects "Log out all devices".
- Password change or password reset.
- Account locked or disabled.
- Credential/session exposure detected.
- Significant change in permissions or authentication factors.
- Administrator revokes sessions during incident response.

Sessions can be indexed by user ID to iterate and revoke each session. Another approach uses a **session version / auth epoch** at the account level:

1. Each session stores `auth_version` at creation time.
2. The user record stores the current `auth_version`.
3. When revoking all sessions, increment `auth_version`.
4. Every request compares the session's version against the current version; reject if they differ.

Versioning enables bulk revocation without deleting individual records, though it requires reading the updated version quickly and consistently. If the version is cached too long, old sessions may still be accepted during the cache TTL.

### 5.3. Revoking a session from a specific device

A "Your devices" UI can display active sessions with non-sensitive metadata:

- Device name or browser type inferred from `User-Agent`.
- Creation and most recent activity timestamps.
- Approximate location if privacy policy permits.
- Session status and expiration time.
- A "Current device" label.

Users should be able to revoke a specific session. Never display session IDs, refresh tokens, or cookies in the UI. Metadata like IP and location are advisory hints, not absolute proof of device identity.

## 6. Expiration, idle timeout, and absolute timeout

Session invalidation can be triggered by the user, an administrator, a security event, or a timeout.

### 6.1. Idle timeout

**Idle timeout** limits inactivity duration. Each valid request can update `last_seen_at`; if the current time exceeds the allowed interval since the last activity, the server rejects the session.

Example: a session expires after 30 minutes without valid activity.

Do not update `last_seen_at` for arbitrary requests arriving at the server. Define which requests represent user activity while the session is valid; otherwise polling or background requests can keep sessions alive indefinitely.

### 6.2. Absolute timeout

**Absolute timeout** limits total session lifetime from creation or re-authentication, regardless of frequent user activity.

Example: a session expires at most 12 hours after login. To continue, the user must re-authenticate.

### 6.3. Combining both timeouts

```text
created_at       last_seen_at                   now
    |------------------|--------------------------|
    |<-- absolute age -------------------------->|
                       |<------ idle age -------->|

Session valid when:
  now < absolute_expires_at
  AND now - last_seen_at < idle_timeout
  AND revoked_at IS NULL
```

Cookie `Max-Age`/`Expires` can be set equal to or shorter than the applicable limit, yet the server must check expiry itself. Never use cookie lifetime as the sole decision source since clients can edit or manually send cookies.

### 6.4. Sliding expiration and cookie renewal

Some systems extend the idle deadline when the user is active. This is **sliding expiration**. It must be paired with an absolute timeout so continuous activity does not keep the session alive forever.

When renewing a cookie, the server must ensure the session is still active and unrevoked. Never extend merely upon receiving a syntactically valid session ID. Under concurrent requests, update deadlines safely so stale requests do not overwrite revocation status or extend expired sessions.

## 7. Session rotation and invalidation

**Rotation** replaces the session ID with a new ID, typically after login, privilege elevation, password change, or sensitive events. The old ID must be invalidated per policy.

Safe flow:

1. Verify current identity and permissions.
2. Generate a new session ID using a cryptographically secure random number generator.
3. Bind the new session state to the authenticated identity/permissions.
4. Revoke the old session ID or mark it as forwardable only during a very brief grace window if compatibility requires.
5. Send the new cookie with secure attributes.
6. Prevent the old session from performing sensitive operations.

Rotation mitigates session fixation and narrows the window of use for old credentials. Swapping the cookie in the browser without invalidating the old ID on the server is not secure rotation.

## 8. Stateful sessions vs. stateless tokens

### 8.1. Stateful sessions

With stateful sessions, the server stores session state in a database, cache, or session store.

Advantages:

- Revoking a session is relatively direct by deleting or marking it revoked.
- User sessions can be enumerated.
- Idle timeouts, absolute timeouts, and per-request state checks are straightforward.
- Permission changes or revocations can take effect quickly when reading from a consistent store.

Costs:

- Requires a session store with appropriate availability and performance.
- Multiple server instances must share a state store or synchronization mechanism.
- Must handle caching, replication, and store failures.
- Each request may require a session lookup or check.

### 8.2. Stateless access tokens/JWTs

With self-contained access tokens (e.g., JWTs), the server can verify signatures and claims without looking up a session record on every request. This makes early revocation harder: issued tokens can remain valid until `exp` if resource servers verify only signature and expiration.

Common strategies:

| Strategy | How it works | Trade-offs |
|---|---|---|
| Short-lived access token | Token expires naturally after a short window | Reduces risk window but does not revoke immediately |
| Denylist by `jti` | Store revoked token IDs and check on every request | Requires server-side state, reducing stateless benefits |
| Token version/auth epoch | Compare user or session version claim against server state | Requires version lookup and cache management |
| Introspection | Resource server asks authorization server if token is active | Adds latency and central-service dependency |
| Revoke refresh token | Prevents issuing new access tokens | Existing access tokens may remain valid until `exp` |
| Sender-constrained tokens | Binds tokens to cryptographic keys or clients | Higher complexity; lowers value of stolen tokens |

Never claim "JWT logout" has revoked tokens merely because the browser deleted tokens from storage. If immediate revocation is needed, the architecture must include server-side state checks or very short token lifetimes with explicitly accepted risk.

### 8.3. Refresh-token rotation and token families

A common pattern pairs short-lived access tokens with longer-lived refresh tokens. On each successful refresh, the authorization server issues a new refresh token and invalidates the old one.

If an old refresh token is reused after rotation, the server can treat that as evidence of token duplication. The server should revoke the entire **token family** and require re-authentication per policy.

Logout must revoke the refresh token or token family on the server while deleting any cookie holding the refresh token in the browser. If the refresh token is stored in an `HttpOnly` cookie, the refresh endpoint still requires proper CSRF protection when cookies are auto-sent.

## 9. Multiple server instances and invalidation consistency

An application running across multiple instances must ensure every instance sees the latest revocation state.

Example:

```mermaid
flowchart LR
    B["Browser / stolen cookie"] --> A1["App instance A"]
    B --> A2["App instance B"]
    A1 --> S["Shared session store"]
    A2 --> S
    L["Logout request"] --> A1
    A1 -->|"Revoke session"| S
    S -->|"Revoked state"| A2
```

If each instance stores session state in local memory, logging out through instance A may not affect instance B. When the load balancer routes the next request to B, the old session may still be accepted.

Design requirements:

- Use a shared session store or consistent revocation event mechanism.
- Ensure cache invalidations propagate to all instances.
- Use short TTLs and appropriate fail-closed rules for sensitive session caches.
- Prevent slow read replicas from keeping revoked sessions active longer than acceptable.
- Define behavior when the session store is unavailable: for sensitive actions, sessions generally cannot be accepted without verifying required state.
- Record revocation timestamp and correlation ID without logging raw session IDs.

**Fail-open** during store outages can leave revoked sessions accessible. **Fail-closed** can cause service disruption when the store fails. This is a risk-and-availability trade-off that must be explicitly designed per endpoint sensitivity.

## 10. Race conditions and in-flight requests

Revoking a session does not automatically cancel an in-flight request that passed authentication checks before revocation occurred.

Example:

1. Request A verifies the session is active.
2. The user or administrator revokes the session.
3. Request A proceeds to process the transaction and write data.

If business logic requires strict revocation enforcement, check session/version at commit time or combine with appropriate transactions/locking. For financial or high-privilege operations, checking auth only at request start may be insufficient for long-running requests.

Measures:

- Re-check session status close to the moment a sensitive operation executes.
- Use transactions and version/revocation conditions inside update statements.
- Use idempotency keys for retryable operations.
- Cancel background jobs if the session/user is revoked when acting on user authority.
- Distinguish pre-revocation approved requests from post-revocation new requests in business policy.

Never claim logout cancels all running work unless the system has explicit cancellation or re-verification mechanisms.

## 11. Browser state after logout: tabs, cache, and service workers

### 11.1. Multiple tabs sharing cookies

Tabs within the same browser profile and cookie scope generally share cookies. When one tab logs out and the browser receives an expired `Set-Cookie`, other tabs will send subsequent requests without that cookie.

However, another tab may still display a previously loaded DOM. This does not mean the server session remains valid, though sensitive data may remain visible on screen or in tab memory.

### 11.2. Notifying logout across tabs

Applications can use `BroadcastChannel` or `storage` events to notify UI across tabs:

```js
const channel = new BroadcastChannel("auth-events");

function notifyLogout() {
  channel.postMessage({ type: "LOGOUT" });
}

channel.addEventListener("message", (event) => {
  if (event.data?.type === "LOGOUT") {
    // Update UI only: clear displayed state and navigate to login.
    // The server remains the authority on whether the session is valid.
    window.location.assign("/login");
  }
});
```

This is solely UX synchronization. Never treat cross-tab messages as security proof or a substitute for server-side invalidation; tabs can be closed, suspended, or miss messages.

### 11.3. `Cache-Control` for sensitive responses

Account pages or sensitive data typically require strict caching policies, such as:

```http
Cache-Control: no-store
```

`no-store` instructs HTTP caches not to store the response. It does not guarantee erasure of script-copied data, screenshots, in-memory DOM, IndexedDB data, or Cache Storage. If the app uses a service worker, review how API/private pages are cached and clear caches appropriately on logout.

For sensitive data, the server must still validate the session on every API access. Never rely on the browser automatically clearing page contents after logout.

### 11.4. Back-forward cache (bfcache)

Browsers can restore a page from the back-forward cache for fast backward navigation. A restored page can redisplay the prior DOM. Applications can listen to `pageshow` and check `event.persisted` to update the UI or force data reload; however, the decisive control remains the server rejecting requests with revoked sessions.

Example updating the UI when a page is restored:

```js
window.addEventListener("pageshow", (event) => {
  if (event.persisted) {
    // Re-check login state with the server.
    // Do not treat restored DOM data as proof of a valid session.
    refreshAuthenticatedView();
  }
});
```

Do not treat hiding content with JavaScript as protection for previously displayed data. Under high security requirements, minimize sensitive data held in DOM/client caches and always enforce server-side authorization.

## 12. Logout implementation examples

### 12.1. Server-side pseudocode

A logout endpoint can perform:

```text
POST /logout
  1. Verify CSRF and request context
  2. Read current session from cookie
  3. Look up session and confirm status
  4. Mark revoked / delete session in store
  5. Revoke refresh token family if applicable
  6. Emit expired Set-Cookie with matching cookie scope
  7. Return no-store response
```

The endpoint should be idempotent: calling logout again with an already-expired or revoked session should still return an appropriate result without creating a new session or leaking session details.

### 12.2. Node/Express example with `express-session`

Illustrative example for an app configured with `express-session` using cookie name `__Host-session`, `Path=/`, `Secure`, `HttpOnly`, `SameSite=Lax`, and no `Domain`:

```js
app.post("/logout", requireCsrfProtection, (req, res, next) => {
  const cookieOptions = {
    path: "/",
    secure: true,
    httpOnly: true,
    sameSite: "lax",
  };

  req.session.destroy((error) => {
    if (error) return next(error);

    res.clearCookie("__Host-session", cookieOptions);
    res.set("Cache-Control", "no-store");
    return res.status(204).end();
  });
});
```

Notes:

- `express-session` must be configured with cookie name `__Host-session`; middleware defaults may differ.
- The backing store must properly support `destroy`/invalidation and be shared across instances.
- Do not configure `Domain` for `__Host-session` cookies.
- Depending on framework version, `clearCookie` and cookie serialization have specific details; verify the actual `Set-Cookie` response in Network.
- If a session ID was copied, `destroy` must ensure the store stops accepting the old ID.
- If the app uses separate refresh tokens or token families, revoke them at the authorization server as well.

This is an illustrative snippet; verify CSRF middleware, session store, and cookie options for your framework version before production deployment.

### 12.3. Post-logout response

You may return `204 No Content` or redirect to a public page. Never place session IDs, cookies, or sensitive user information in redirect URLs or response bodies.

If redirecting, redirect only to validated internal URLs to prevent open redirects. Post-logout login pages should display no old session data and must not cache private information.

## 13. Testing session invalidation

### Exercise A — Confirm the server rejects old sessions

1. Log into a demo app over HTTPS/localhost.
2. Open DevTools → **Network** and save a successful authenticated request.
3. Note the cookie name without copying or sharing real session values.
4. Log out using the application endpoint.
5. Verify the response contains an expired `Set-Cookie` with matching name and scope.
6. Send a request to an authenticated endpoint using the old cookie in a controlled test environment.
7. Confirm the server returns `401`/appropriate redirect and the session store marks the record revoked or removes it.

Goal: prove the old credential is rejected on the server, not merely that the browser deleted the cookie.

### Exercise B — Verify cookie deletion scope

Create test cookies with different scopes:

```http
Set-Cookie: demo_host=one; Path=/; Secure; HttpOnly
Set-Cookie: demo_path=two; Path=/admin; Secure; HttpOnly
Set-Cookie: demo_domain=three; Domain=example.test; Path=/; Secure; HttpOnly
```

Attempt to delete each cookie using headers with the matching name and exact `Domain`/`Path`. Inspect Storage to see which cookies persist. Run this on a test domain you control, never with real sessions.

### Exercise C — Verify multiple tabs

1. Log in and open the same app in two tabs.
2. Keep a page with loaded data open in the second tab.
3. Log out from the first tab.
4. Inspect cookies in Storage and the second tab's UI.
5. Call an authenticated API from the second tab.
6. Confirm the API rejects the request because the session is revoked, even though the old DOM may remain displayed until the UI updates.

Test toggling `BroadcastChannel` on/off to distinguish UI notifications from server-side decisions.

### Exercise D — Verify revoking all sessions

1. Log in on two browser profiles or two test devices.
2. Use "Log out all devices" or a test admin endpoint to increment the auth version / revoke all sessions.
3. Send requests from both profiles.
4. Confirm all old sessions are rejected.
5. Log in again and confirm the new session works under the current version.

### Exercise E — Verify refresh-token rotation

In an OAuth/OIDC test environment:

1. Log in and receive an access token and refresh token.
2. Use the refresh token once to obtain new tokens.
3. Attempt to reuse the old refresh token.
4. Confirm the authorization server detects reuse per policy and revokes the token family or rejects the request.
5. Log out and attempt to refresh again; the revoked token must be rejected.

Never send real access/refresh tokens into console logs, tickets, or study documents.

## 14. Common mistakes

| Misconception or bad practice | Why it is wrong | Proper practice |
|---|---|---|
| Only deleting the cookie on logout | Copied session IDs still work | Revoke server-side and delete cookie |
| Only revoking server-side without deleting cookie | Browser keeps sending the old credential | Delete cookie with matching scope |
| Using GET for logout | Can be triggered by cross-site navigation | Use POST and CSRF protection |
| Relying solely on cookie `Max-Age` | Client can keep/copy cookies; server session remains active | Server enforces timeouts and revocation itself |
| Assuming deleting a JWT from `localStorage` revokes it | Copied tokens stay valid until `exp` without revocation checks | Denylist, introspection, versioning, or short-lived access tokens |
| Storing sessions in per-instance local memory | Logout on one instance does not update others | Shared store or consistent revocation mechanism |
| Allowing long requests to finish without re-checking | Request may commit after revocation | Re-check status near commit time for sensitive actions |
| Assuming logout clears DOM in all tabs | Other tabs may retain loaded content | UI sync, `no-store`, and server authorization |
| Assuming `no-store` deletes all data copies | DOM, screenshots, IndexedDB, and app caches may persist | Manage client caches separately; minimize stored data |
| Ignoring refresh tokens | New access tokens can still be minted after logout | Revoke refresh token/family |
| Logging session IDs | Logs become a store of bearer credentials | Mask/redact and log only correlation metadata |

## 15. Invalidation design checklist

Before releasing a session system, verify:

1. **Credentials:** Random, unpredictable session IDs containing no personal information.
2. **Server authority:** The server store is the source of truth for active/revoked status; cookies only carry identifiers.
3. **Logout:** Uses `POST`, CSRF protection, and server-side revocation before reporting success.
4. **Cookie deletion:** Matches name, host, `Domain`/`Path`, and prefix requirements; omit `Domain` for host-only cookies.
5. **Timeouts:** Server enforces idle timeout and absolute timeout.
6. **Rotation:** Rotate session ID after login, privilege elevation, and sensitive events; invalidate old IDs.
7. **Global revoke:** Mechanism exists to revoke all sessions on password change, account lock, or compromise detection.
8. **Token architecture:** For JWTs, explicitly define revocation, expiry, introspection, or token versioning strategies.
9. **Refresh tokens:** Rotation, reuse detection, and family revocation implemented if refresh tokens are used.
10. **Distributed systems:** Shared store, cache invalidation, consistency, and fail-closed behavior are defined.
11. **Concurrency:** Evaluate in-flight requests, background jobs, and commit-time checks after revocation.
12. **Browser state:** Handle multiple tabs, bfcache, service workers, IndexedDB, and sensitive response caches.
13. **Observability:** Log logout/revocation events without logging raw cookies, session IDs, or tokens.
14. **Verification:** Test requests using old sessions, multiple tabs, multiple instances, and refresh-token reuse.

## 16. Review questions

1. Why does deleting a cookie not equal invalidating a session?
2. What actions must secure logout perform on the browser and server?
3. Why should logout use `POST` and include CSRF protection?
4. Which scope attributes must cookie deletion match?
5. What is the difference between idle timeout and absolute timeout?
6. Why does sliding expiration still require an absolute timeout?
7. How does session rotation differ from issuing a new cookie?
8. Why are stateless JWTs hard to revoke immediately?
9. How does refresh-token rotation detect reuse?
10. Why is a shared session store important when running multiple instances?
11. Can a request that passed session checks before revocation still proceed?
12. Can `BroadcastChannel` replace server-side invalidation?
13. Does `Cache-Control: no-store` delete DOM data or screenshots?
14. Why does logging out all devices require a server-side version/revocation mechanism?

**Guided answers:** (1) Cookies may have been copied; the server still accepts the ID unless revoked. (2) Revoke the session, clear the cookie with matching scope, handle UI/caches, and revoke refresh credentials if any. (3) Logout changes state and `GET` can be triggered by cross-site navigation. (4) Name, host, `Domain`, and `Path`, while honoring prefixes like `__Host-`. (5) Idle relies on recent activity; absolute caps total duration from creation/authentication. (6) With sliding-only, continuous activity could extend a session indefinitely. (7) Rotation must invalidate the old ID on the server. (8) Resource servers may validate only signature and `exp` without revocation state. (9) Reusing an already-rotated old token indicates duplication; the server can revoke the family. (10) So all instances see revocation status. (11) Possibly, unless re-checked at commit time; concurrency controls are needed for sensitive actions. (12) No; it is only UI sync. (13) No. (14) A browser cannot delete cookies across every device; the server must reject all old sessions.

## 17. References

- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): Session lifecycle, timeouts, rotation, and invalidation.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): Re-authentication, logout, and authentication management.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF tokens, `SameSite`, and request-origin validation.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): Protocol for revoking access and refresh tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): Modern OAuth security practices, including refresh-token rotation and reuse detection.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Cookie scope and cookie expiration.
- [MDN — Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control): Cache directives such as `no-store`.
- [MDN — Back/forward cache](https://developer.mozilla.org/en-US/docs/Glossary/bfcache): How browsers restore pages from the back-forward cache.
- [MDN — Broadcast Channel API](https://developer.mozilla.org/en-US/docs/Web/API/Broadcast_Channel_API): Communication across same-origin browsing contexts.

**Connection to the web security model:** Session invalidation must be decided on the server. Cookies are credentials sent by the browser; deleting a cookie clears storage in one browser, whereas revoking invalidates the old credential everywhere the server checks state. Reliable logout combines server-side revocation, matching-scope cookie deletion, CSRF protection, timeout/rotation management, refresh-token revocation, and tab data/cache cleanup.
