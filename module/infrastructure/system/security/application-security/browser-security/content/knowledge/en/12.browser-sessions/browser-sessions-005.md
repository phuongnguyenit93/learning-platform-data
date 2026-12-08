# Session expiry

> **Chapter:** Browser Sessions  
> **Lesson:** Session expiry — lifecycle and handling expired sessions  
> **Module scope:** **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** — analyzing security boundaries between the browser, origins, cookies, and web applications to understand Same-Origin Policy (SOP), CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defense with CSP, Trusted Types, security headers, and hands-on verification.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **browser cookie expiration** from **server-managed login session expiration**.
2. Explain idle timeout, absolute timeout, sliding expiration, and session renewal.
3. Describe how the browser sends cookies, how the server validates sessions, and what happens when a session expires.
4. Design workflows for renewal, session ID rotation, refresh tokens, and session revocation.
5. Properly handle expiration states across multiple tabs, in-flight requests, APIs, and page navigations.
6. Reduce the risk of data exposure after logout or expiry using cache policies, authorization checks, and handling pages restored from the back-forward cache.
7. Test session expiry using DevTools, server logs, and time-based scenarios.

## 1. What is session expiry?

**Session expiry** is the point at which a login session is no longer accepted for authenticated operations. A session can expire due to inactivity over a period, exceeding its maximum lifetime, revocation by the user or administrator, or invalidation by a security system.

For example, a user logs into an application at **https://app.example**. The browser receives a cookie containing a session identifier. On matching requests, the browser automatically sends that cookie. The server uses the identifier to look up the session, identify the user, and check its state:

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant S as Server
    participant DB as Session store

    U->>B: Log in
    B->>S: POST /login
    S->>S: Verify credentials
    S->>DB: Create new session
    DB-->>S: Session ID
    S-->>B: Set-Cookie: session=...
    B->>S: GET /account + Cookie
    S->>DB: Check session and expiry
    DB-->>S: Valid session
    S-->>B: 200 OK
    Note over U,DB: After the session expires
    B->>S: GET /account + old Cookie
    S->>DB: Check session
    DB-->>S: Expired / revoked
    S-->>B: 401 Unauthorized
```

Key point: **a cookie still residing in the browser does not prove the session is still valid**. The cookie is only information sent by the browser; the server is the party that decides whether the session remains valid.

Conversely, a cookie can be deleted by the browser or expire before the server session expires. In that case, the browser stops sending the old identifier, even though the session record on the server may still exist until cleaned up.

## 2. Two different types of lifetimes

A login system typically has at least two independent clocks:

1. **Cookie lifetime:** how long the browser stores and can send the cookie per its cookie attributes.
2. **Server session lifetime:** how long the server accepts the session identifier and corresponding session state.

### 2.1. Cookie lifetime

For example, the server returns:

```http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

**Max-Age=1800** instructs the browser to retain the cookie for 1,800 seconds from receipt. If **Expires** is used, the server sets an expiration timestamp as an HTTP date/time.

A cookie without `Expires` or `Max-Age` is typically a **session cookie** by cookie definition; the browser may delete it when the browser session ends. However, the browser-session concept is not synonymous with an application's login session. Browsers can restore session cookies via session-restore features or exhibit product-specific behavior.

Common attributes:

| Attribute | Effect | Relation to expiry |
|---|---|---|
| **Max-Age** | Cookie lifetime in seconds | Browser stops storing/sending the cookie after the specified duration |
| **Expires** | Cookie expiration timestamp | Cookie expires according to timestamp |
| **Secure** | Sends cookie only over secure connections per browser rules | Does not set server session lifetime |
| **HttpOnly** | JavaScript cannot read the cookie via `document.cookie` | Does not automatically expire a session |
| **SameSite** | Controls cookie transmission in same-site/cross-site contexts | Does not replace idle/absolute timeouts |
| **Path / Domain** | Defines cookie transmission scope | Neither an expiration limit nor a session authorization boundary |

If both `Max-Age` and `Expires` are present, `Max-Age` takes precedence in determining cookie lifetime.

### 2.2. Server session lifetime

The server typically stores a session record containing fields such as:

- Session ID or lookup key.
- User ID and authentication state.
- Session creation timestamp.
- Most recent activity timestamp.
- Absolute expiration timestamp.
- Revocation status or security version.
- Additional metadata needed for business logic, device tracking, or authentication assurance level.

Illustrative data example:

```json
{
  "sessionIdHash": "hash-of-random-id",
  "userId": "user-123",
  "createdAt": "2026-11-22T08:00:00Z",
  "lastSeenAt": "2026-11-22T08:18:00Z",
  "absoluteExpiresAt": "2026-11-22T16:00:00Z",
  "revokedAt": null
}
```

In real systems, do not store plaintext session IDs unnecessarily; store a hash or lookup identifier appropriate to the design. The record above illustrates only the time fields.

The server validates session state on every request requiring authentication, or uses a cache/session store with suitable consistency. If the record is expired, revoked, or no longer valid, the server rejects the request.

### 2.3. Comparison table

| Scenario | Cookie in browser | Session on server | Result |
|---|---|---|---|
| Cookie valid, session valid | Present | Valid | Request can be authenticated |
| Cookie valid, session expired | Present | Expired | Server rejects; cookie may be cleared |
| Cookie expired, session valid | No longer sent | May still exist | Browser cannot use the old session ID |
| Cookie deleted manually | Gone | May still exist | User must log in again; old session needs cleanup/revocation per policy |
| Session revoked | May remain | Revoked | Server rejects even if the cookie has not expired |
| Browser closed | Session cookie may be deleted | May still exist | Closing the browser cannot be relied upon to ensure the server session is destroyed |

## 3. Three primary timeout strategies

A system may combine multiple timeout policies. Distinguish the goal of each.

### 3.1. Idle timeout — expiration on inactivity

**Idle timeout** limits the time elapsed since the last valid activity.

Example:

- Idle timeout: 20 minutes.
- User is active at 10:00.
- No request counted as activity occurs afterward.
- From 10:20 onward, the session is no longer accepted.

Idle timeouts help when a user leaves a logged-in computer unattended. However, clearly define which requests count as activity. Background requests, polling, or analytics could continually extend the idle timeout even when the user is not actually interacting.

Do not extend the session simply because any arbitrary request reaches the server. Only update activity for meaningful, authenticated requests, while throttling write frequency.

### 3.2. Absolute timeout — maximum lifetime

**Absolute timeout** limits the total duration of a session since creation or the most recent authentication per policy.

Example:

- Absolute timeout: 8 hours.
- The user performs actions every 5 minutes.
- Idle timeout never triggers.
- Yet once 8 hours have elapsed since session creation, the session expires.

Absolute timeouts prevent a session from living indefinitely merely because a user or background process continually sends requests.

For sensitive operations, the system may require re-authentication sooner or apply a separate lifetime for authentication assurance.

### 3.3. Sliding expiration — renewal on activity

**Sliding expiration** extends the idle deadline on each valid activity.

Example:

- Idle timeout of 20 minutes.
- Valid request at 10:00 → idle deadline 10:20.
- Valid request at 10:12 → new deadline 10:32.
- Valid request at 10:28 → new deadline 10:48.

However, sliding expiration **must not exceed the absolute timeout**. A common model:

```text
effective_expiry = min(
  last_valid_activity + idle_timeout,
  session_created_at + absolute_timeout
)
```

Where:

- **last_valid_activity** is the timestamp of activity accepted by the server.
- **idle_timeout** is the inactivity limit.
- **session_created_at** is the session creation timestamp.
- **absolute_timeout** is the total lifetime limit.

### 3.4. Visualizing the two clocks

```mermaid
flowchart TD
    A["Login: create session"] --> B["Session active"]
    B --> C{"Valid activity?"}
    C -->|Yes| D["Update lastSeenAt / idle deadline"]
    D --> E{"Reached absolute deadline?"}
    E -->|No| B
    E -->|Yes| X["Expired"]
    C -->|No| F{"Exceeded idle timeout?"}
    F -->|No| B
    F -->|Yes| X
```

This is the high-level logic. The server must evaluate deadlines consistently, even when requests arrive concurrently from multiple tabs or multiple application instances.

## 4. Computing expiry on the server

One way to express expiration:

```js
function isSessionExpired(session, now) {
  const idleDeadline =
    session.lastSeenAt + session.idleTimeoutMs;

  const absoluteDeadline =
    session.createdAt + session.absoluteTimeoutMs;

  const effectiveDeadline = Math.min(
    idleDeadline,
    absoluteDeadline
  );

  return (
    session.revokedAt !== null ||
    now >= effectiveDeadline
  );
}
```

This is pseudocode. In real systems, define timestamp types, timezones, precision, and handling of missing fields.

### 4.1. Use the server clock as the source of truth

Never trust timestamps sent by client-side JavaScript to decide whether a session is still valid. Users can alter device clocks, tamper with requests, or call APIs directly.

The server should use synchronized system clocks (e.g., NTP) and store timestamps consistently, usually in UTC. With multiple server instances, minimize clock skew so one instance does not accept a session while another rejects it.

The client can display estimated remaining time to improve UX, **but the final decision always belongs to the server**.

### 4.2. Avoid writing to the DB on every request for renewal

If every request updates `lastSeenAt`, the system may generate heavy write traffic. Optimization approaches include:

- Write only after a minimum interval has elapsed since the previous update.
- Perform atomic updates in the session store.
- Use the session store's TTL for idle expiry while still enforcing absolute expiry separately.
- Use a cache with appropriate invalidation if sessions can be revoked immediately.
- Prevent race conditions when multiple requests renew concurrently.

Never sacrifice session revocation capability or consistency just to save a write.

### 4.3. Race conditions under concurrent requests

For example, two tabs send requests nearly simultaneously:

- Request A reads the old `lastSeenAt`.
- Request B reads the same old value.
- A updates `lastSeenAt` to a newer timestamp.
- B overwrites it with an older timestamp due to slower processing.

If updates are non-atomic, the idle deadline can move backward or yield inconsistent expiry results.

A common solution is a conditional update or atomic operation so `lastSeenAt` only moves forward:

```sql
UPDATE sessions
SET last_seen_at = GREATEST(last_seen_at, :now)
WHERE session_id_hash = :session_id_hash
  AND revoked_at IS NULL
  AND absolute_expires_at > :now;
```

Exact syntax and `GREATEST` support depend on the database. This illustrates the concept, not a universal query for every DBMS.

## 5. Session expiry and session renewal

When a session approaches expiration or has expired, the application can handle it in several ways:

- Display a warning and prompt the user to confirm continuation.
- Extend the session after verifying the user still holds authorization.
- Require re-login.
- Require step-up authentication for sensitive actions.
- Revoke refresh tokens or sessions when risk signals appear.

### 5.1. Pre-expiration warnings

The client can receive non-sensitive metadata from the server:

```json
{
  "expiresAt": "2026-11-22T16:00:00Z",
  "reauthenticationRequired": false
}
```

The UI can display "Session expiring soon". However, this timestamp is for display only. When the user clicks "Continue", the server must still validate the current session and decide whether to extend it or require re-authentication.

Never send session IDs, refresh tokens, or session secrets in JSON just so the client can run a countdown.

### 5.2. Sliding renewal

If the user is active and the session remains valid, the server can update the idle deadline. It can simultaneously refresh the cookie via `Set-Cookie` so the cookie lifetime is not shorter than needed.

However, **renewing the cookie does not automatically renew the server session**. Likewise, updating the server session does not automatically keep the browser cookie alive longer. Both operations must be coordinated per policy.

### 5.3. Never resurrect an expired session

If a session has expired or been revoked, never automatically treat the next request as fresh activity to restore the old session.

The safe flow is typically:

1. The server determines the session is no longer valid.
2. Reject the authenticated request.
3. Clear the session cookie if appropriate.
4. Require re-login or re-authentication.
5. Generate a **new session ID** after successful authentication.

Never reuse an old session ID after the user logs back in; generating a new session ID reduces session fixation risk.

## 6. Session ID rotation and refresh tokens

Session expiry often works alongside credential replacement mechanisms.

### 6.1. Rotating the session ID

Session IDs should be replaced at key moments:

- After successful login.
- After privilege elevation or completing step-up authentication.
- When the authentication assurance level changes.
- When risk detection requires rotating session credentials.

Workflow:

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant S as Server
    participant DB as Session store
    U->>B: Submit login credentials
    B->>S: POST /login
    S->>S: Authentication succeeds
    S->>DB: Create new session ID
    S->>DB: Revoke previous session ID (if any)
    S-->>B: Set-Cookie with new ID
    B->>B: Replace old cookie with new cookie
```

The ID must be sufficiently random, unpredictable, and transmitted in a cookie with appropriate attributes. Never place IDs in URLs because URLs can appear in history, logs, and referrers.

### 6.2. Access tokens and refresh tokens

Some systems use short-lived access tokens paired with longer-lived refresh tokens:

- **Access token:** used to call APIs; expires relatively quickly.
- **Refresh token:** used to obtain new access tokens; must be protected and can be rotated/revoked.
- **Session/authorization server:** manages refresh state, detects token reuse, or revokes when needed.

An expired access token does not necessarily force immediate re-login if the refresh token remains valid and policy permits renewal. Conversely, a revoked or expired refresh token forces re-authentication.

With refresh-token rotation, on every successful use the server issues a new token and invalidates the old token. If the old token is reused, the system can treat that as a sign of token theft and revoke the entire token family per policy.

Do not store long-lived refresh tokens in `localStorage` just for convenience when calling APIs. For web apps, consider a backend-for-frontend (BFF) architecture or properly designed `HttpOnly` cookies to reduce JavaScript token theft risk.

### 6.3. JWT `exp` does not equal immediate logout

JWTs typically carry an `exp` claim defining when the token is no longer valid. However, a self-contained JWT may still pass validation until `exp` unless the server has additional revocation or state checks.

If immediate logout/revocation is needed, the architecture can use:

- Short-lived access tokens.
- Server-stored and revocable refresh tokens.
- A token denylist or session/version check when needed.
- Rotation and reuse detection.
- Account- or device-level revocation mechanisms.

Do not confuse a JWT's `exp` with cookie expiry or session idle timeout.

## 7. How should the server respond when a session expires?

The response depends on request type and application contract.

| Context | Typical appropriate behavior |
|---|---|
| Navigation to a login-required page | May redirect to the login page with an allowlisted return path |
| Fetch/XHR API | Return **401 Unauthorized** with a clear response format |
| Authenticated user lacking permission | Return **403 Forbidden** |
| Refresh token expired/revoked | Require re-login |
| Session revoked for security | Reject request, require re-authentication, and record appropriate audit events |
| CSRF token expired | Return a dedicated CSRF error per contract; client reloads token/safe flow |

### 7.1. APIs should return 401 instead of an ambiguous HTML redirect

API example:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store

{"error":"session_expired","reauthenticationRequired":true}
```

The frontend can recognize the error and show a re-login dialog.

If an API redirects to an HTML login page and returns `200`, a frontend expecting JSON can hit parse errors. For APIs, status `401` and a JSON response are generally cleaner to handle.

### 7.2. 401 and 403 are not the same

- **401 Unauthorized:** the request lacks valid authentication credentials, or the session has expired/become invalid.
- **403 Forbidden:** the server understands the identity or credentials but denies access per authorization policy.

Do not return `403` for all expiry cases if the client needs to know re-login is required. Conversely, do not use `401` to mask authorization failures.

### 7.3. Safe redirection after expiry

If a page requires login, return parameters must be controlled:

```text
/login?returnTo=/account/orders
```

Allow only internal routes or allowlisted URLs. Never accept arbitrary client-supplied URLs to prevent open redirects.

After re-login, the server should create a new session, verify access permissions for the target, and redirect to the appropriate page.

## 8. Session expiry across multiple tabs and multiple requests

A user can open the same application in multiple tabs. Each tab has its own UI state but typically shares same-origin cookies.

### 8.1. Cookies are shared; UI state does not sync automatically

For example:

- Tab A is displaying an account page.
- Tab B logs out.
- The server revokes the session and the browser deletes the cookie.
- Tab A still retains previously rendered UI data.

Tab A's content does not disappear automatically merely because the cookie was deleted. Tab A's next request will be rejected by the server, yet data already in the DOM can remain visible until the UI updates.

Therefore, upon logout/expiry:

- Synchronize logout events across tabs if needed.
- Clear sensitive data from client state when a logout status is received.
- When a tab regains focus, re-check the session with the server before displaying protected data.
- Never treat hiding buttons or clearing UI as an authorization control; APIs must verify every request.

### 8.2. Synchronizing via `BroadcastChannel`

Same-origin tabs can exchange events using `BroadcastChannel`:

```js
const channel = new BroadcastChannel('auth-events');

channel.addEventListener('message', (event) => {
  if (event.data?.type === 'SESSION_ENDED') {
    clearSensitiveClientState();
    showLoginRequired();
  }
});

function announceLogout() {
  channel.postMessage({ type: 'SESSION_ENDED' });
  clearSensitiveClientState();
}
```

This is strictly UI synchronization. Never treat this message as proof that the server revoked the session; the server must perform real logout and session revocation.

If `BroadcastChannel` is unavailable, `storage` events or another sync approach may be considered. Note that cross-origin tabs do not share these mechanisms the way same-origin tabs do.

### 8.3. Multiple concurrent requests hitting expiry simultaneously

When an access token or session expires, several requests may receive `401` at the same time. If each request triggers its own refresh, the system can send multiple refresh requests, causing race conditions or reusing an old refresh token after rotation.

A client-side pattern is **single-flight refresh**: only one refresh runs at a time; other requests await that result. However, this logic is only a coordination optimization. The server must still protect refresh-token rotation and handle retries safely.

Illustrative pseudocode:

```js
let refreshPromise = null;

async function refreshOnce() {
  if (!refreshPromise) {
    refreshPromise = refreshSessionOnServer()
      .finally(() => {
        refreshPromise = null;
      });
  }

  return refreshPromise;
}
```

Do not retry infinitely. Only retry requests when non-duplication of side effects is guaranteed, or use idempotency keys where needed. For a payment/order `POST`, do not blindly retry merely upon receiving `401` if transaction status is unknown.

## 9. Logout, expiry, and session revocation

**Logout** is an active action to end a session. **Expiry** is the session becoming invalid due to time or policy. Both must be handled on the server.

### 9.1. Safe logout

A logout flow typically includes:

1. Send a logout request with session authentication and appropriate CSRF protection.
2. The server marks the session as revoked or deletes the session record.
3. The server sends `Set-Cookie` to delete the cookie with matching `Path`/`Domain` scope.
4. The browser deletes the cookie if the response is processed.
5. The client clears sensitive state and syncs logout to other tabs.

Example:

```http
HTTP/1.1 204 No Content
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store
```

To delete a cookie, scope attributes must match the original cookie, especially `Path` and `Domain` if present. For `__Host-` cookies, the cookie must be host-only with `Path=/`.

**Deleting the cookie in the browser alone is insufficient** if a previously copied session ID remains valid on the server. Server-side revocation is the decisive step.

### 9.2. Expiry and cleanup

The server session store can purge expired records via TTL or background cleanup. Cleanup may lag; that never means the server may accept an expired session.

Distinguish:

- **Logical expiry:** the server rejects the session as of the deadline.
- **Physical cleanup:** the record is later deleted from the database/cache.

Always check deadlines and revoked status before granting access rather than relying solely on whether a record has been deleted yet.

### 9.3. Revoking all sessions

Users may select "Log out of all devices", or the server may detect account compromise. Multi-session revocation mechanisms are needed:

- Store active sessions per user.
- Increment `sessionVersion` or revoke session records.
- Revoke refresh token families if tokens are used.
- Ensure caches/session stores observe changes promptly.
- Log audit events without plaintext session IDs/tokens.

With stateless JWTs, immediate revocation usually requires adding server-side state or accepting a window during which tokens remain valid. This is an architectural trade-off that must be stated explicitly.

## 10. Sensitive pages after expiry: cache, Back, and BFCache

Session expiration does not automatically erase content already loaded and held in the browser.

### 10.1. `Cache-Control` for sensitive data

Responses containing account details, personal information, or private data usually require strict caching policies:

```http
Cache-Control: no-store
```

In some designs `private` may also be used, though `no-store` is the stronger directive instructing caches not to store the response. Exact settings depend on sensitivity and product requirements.

Do not rely on `no-cache` as a synonym for `no-store`: `no-cache` allows storage but requires revalidation before reuse.

### 10.2. Back-forward cache (BFCache)

Browsers can retain document state so users can navigate quickly using Back/Forward buttons. This is **BFCache**, distinct from standard HTTP cache.

A page can be restored from BFCache after the session has expired or logged out in another tab. When that happens, stale DOM content can appear without a new page-load request at restore time.

For sensitive pages:

- Revalidate the session when the document is restored from BFCache if required by policy.
- Handle the `pageshow` event and check `event.persisted` to detect restored pages.
- Clear or mask sensitive data as needed until the session is verified.
- Never treat BFCache events as a security mechanism replacing server authorization.

Illustrative example:

```js
window.addEventListener('pageshow', async (event) => {
  if (event.persisted) {
    const response = await fetch('/api/session', {
      credentials: 'same-origin',
      cache: 'no-store',
    });

    if (!response.ok) {
      clearSensitiveClientState();
      showLoginRequired();
    }
  }
});
```

This is a UX example, not a standalone security control. Data APIs must still verify sessions on the server; if the session-check request fails due to network issues, the UI should show an unverified state rather than assuming validity by default.

### 10.3. Service workers and application-managed caches

Service workers can store responses in Cache Storage according to application logic. `Cache-Control: no-store` must be evaluated alongside service worker caching code; never assume custom caching logic automatically obeys HTTP policies the way the browser HTTP cache does.

Do not cache sensitive documents or responses in Cache Storage without clear design for encryption, access control, invalidation, and logout. On logout, clear private cache data appropriately; still verify sessions on the server for every API.

## 11. Risks of misdesigned session expiry

| Design mistake | Consequence | Mitigation |
|---|---|---|
| Relying only on cookie `Max-Age` | Valid-looking cookie while session was revoked can be mistaken as active | Server checks session state and deadlines |
| No absolute timeout | Session can live forever via polling or background traffic | Combine idle and absolute timeouts |
| Resetting idle timeout on every request | Unattended machine keeps session alive via background requests | Count only valid activity; throttle renewals |
| Letting client decide expiry | Users can adjust clocks or forge requests | Server clock is the source of truth |
| Not rotating session ID after login | Session fixation risk | Issue new ID after auth/privilege elevation |
| Logout only deletes the cookie | Copied session ID remains usable | Revoke server-side, then delete cookie |
| Skipping authorization check after refresh | Refreshed session might access resources no longer allowed | Authorize on every request |
| Redirecting APIs to HTML login | Fetch expecting JSON fails parsing; ambiguous status | API returns structured `401` |
| Concurrent refreshes from multiple tabs | Token rotation races, repeated retries | Client single-flight + server rotation control |
| Caching sensitive pages | Back button can show stale data | Cache policies, BFCache revalidation, and server checks |
| Failing to revoke sessions on other devices | Attacker retains longer access | Session management and revoke-all |
| Missing `Secure`/`HttpOnly`/`SameSite` on cookies | Higher risk of theft or unintended cookie sending | Proper cookie attributes and CSRF defense |

## 12. Lab A — Observing cookie expiry in DevTools

Perform this on a demo application you own.

1. Log in and open DevTools → **Application/Storage → Cookies**.
2. Record cookie name, `Domain`, `Path`, `Expires`/`Max-Age`, `Secure`, `HttpOnly`, and `SameSite`.
3. Compare a cookie with `Max-Age` against a session cookie (no `Expires`/`Max-Age`).
4. Observe the `Set-Cookie` response when the server extends the session.
5. Delete the cookie via DevTools and call the API again.
6. Compare the outcome against when the cookie remains while the server has marked the session expired/revoked.

**Expected result:** cookie presence does not guarantee the server session is valid; deleting the cookie stops the browser from sending that identifier, but does not itself prove the server record was deleted.

## 13. Lab B — Testing idle and absolute timeouts

Create a test session with short settings, for example:

```json
{
  "idleTimeoutSeconds": 60,
  "absoluteTimeoutSeconds": 180
}
```

Steps:

1. Log in at T0.
2. Send no valid requests for more than 60 seconds; call an authenticated endpoint.
3. Observe the server returning `401`.
4. Log in again; send valid activity every 30 seconds to test the sliding idle timeout.
5. Continue past 180 seconds from T0; verify the absolute timeout still ends the session despite activity.
6. Test background polling and verify whether it counts as activity per policy.

Never use short test timeouts on real accounts or production environments.

## 14. Lab C — Verifying API responses after expiry

From a demo frontend:

```js
async function loadAccount() {
  const response = await fetch('/api/account', {
    credentials: 'same-origin',
    cache: 'no-store',
  });

  if (response.status === 401) {
    showLoginRequired();
    return;
  }

  if (response.status === 403) {
    showForbidden();
    return;
  }

  if (!response.ok) {
    showTemporaryError();
    return;
  }

  renderAccount(await response.json());
}
```

Verify:

- Valid session: API returns `200`.
- Expired session: API returns `401` with a clear error code.
- Valid session lacking permission: API returns `403`.
- Network failure: UI indicates unverified state rather than assuming the user is logged out or still logged in.

Ensure the API enforces server-side authorization on every request; hiding data client-side does not replace that check.

## 15. Lab D — Logout and multiple tabs

1. Open the demo app in two same-origin tabs.
2. Log in on both tabs.
3. Log out in tab A; server revokes the session and deletes the cookie.
4. Broadcast the logout event via `BroadcastChannel`.
5. Observe tab B clearing its UI state.
6. With `BroadcastChannel` disabled or tab B offline, switch to tab B and call the API.
7. Verify the server still rejects the revoked session regardless of whether the UI received the event.

This lab proves **UI sync is a convenience; server-side revocation is the security control**.

## 16. Lab E — BFCache and stale data

On a demo page containing dummy sensitive data:

1. Open the account page.
2. Navigate to another page.
3. In another tab, log out and revoke the session.
4. Navigate back with the **Back** button.
5. Observe `pageshow` and `event.persisted`.
6. Check whether the page revalidates the session before continuing to display or act.
7. Call the data API and verify the server returns `401`.

Never use real personal data. BFCache results depend on browser, page structure, and eligibility conditions.

## 17. Session expiry design checklist

| Item | Question to answer |
|---|---|
| Idle timeout | How long without activity before expiration? Which requests count as activity? |
| Absolute timeout | What is the maximum lifetime of a session? |
| Sliding renewal | When is it extended? Can it exceed the absolute deadline? |
| Cookie lifetime | Do `Max-Age`/`Expires` align with session policy? |
| Cookie attributes | Are `Secure`, `HttpOnly`, `SameSite`, and host/path scope reasonable? |
| Server state | Are expired/revoked states checked on every authenticated request? |
| Session rotation | Does the ID change after login and step-up authentication? |
| Refresh token | Are rotation, revocation, and reuse detection properly implemented? |
| Multi-tab | Are logout/expiry events synchronized in the UI? |
| API contract | Do APIs return clear `401`/`403` without unexpected HTML redirects? |
| Cache | Does private data have appropriate `no-store`/`private` policies? |
| BFCache | Do restored pages revalidate sessions when needed? |
| Logout | Does the server revoke before/alongside cookie deletion? |
| Revoke all | Can sessions on other devices be terminated? |
| Clock | Do servers use synchronized clocks and a single timestamp standard? |
| Audit | Are login, expiry, and revocation logged without secrets? |

## 18. Self-check questions

**1.** If a cookie's `Max-Age` has not elapsed, must the server accept the session?  
**Answer:** No. The server may have expired or revoked the session; the cookie is only browser-sent data.

**2.** Does a session cookie (without `Expires`/`Max-Age`) mean the server session self-destructs when the browser closes?  
**Answer:** No. The browser may delete the cookie when the browser session ends, but the server record requires its own expiry/cleanup policy; browsers can also restore sessions.

**3.** How does idle timeout differ from absolute timeout?  
**Answer:** Idle timeout measures from the last valid activity; absolute timeout caps total lifetime from creation/authentication per policy.

**4.** Should sliding expiration extend indefinitely?  
**Answer:** No. It must be bounded by an absolute timeout or another maximum deadline.

**5.** Should JavaScript-sent timestamps be trusted to determine if a session is still valid?  
**Answer:** No. The server clock is the source of truth; the client only displays estimates.

**6.** Is deleting only the cookie sufficient for logout?  
**Answer:** No. Copied session IDs can still work if the server has not revoked the session.

**7.** What should an API return when a session expires?  
**Answer:** Typically `401` with a clear response; `403` is for authenticated but unauthorized requests.

**8.** Do `Vary` or `SameSite` replace session expiry?  
**Answer:** No. They address caching or cookie-sending policies, not server session lifetime.

**9.** Why rotate the session ID after login?  
**Answer:** To prevent continued use of a session identifier an attacker may already know, mitigating session fixation.

**10.** When a tab is restored from BFCache after logout, can old content remain?  
**Answer:** Yes. Revalidate when appropriate, clear sensitive state, and always enforce server authorization on APIs.

**11.** Does a JWT with `exp` guarantee immediate logout?  
**Answer:** No. Tokens can still be accepted until `exp` without additional revocation or state checks.

**12.** What issue can occur when multiple concurrent requests receive `401`?  
**Answer:** Multiple concurrent refresh requests can collide during token rotation or retry side effects; use client single-flight and server-side rotation control.

## Takeaways

**Session expiry is a server decision about whether a session remains trusted.** Cookie `Max-Age`/`Expires` only govern how long the browser stores and sends the cookie; idle timeout limits inactivity; absolute timeout caps total lifetime; sliding expiration can extend the idle deadline but must not exceed the absolute deadline.

When a session expires or logs out, the server must reject requests, revoke matching sessions/tokens, and return clear responses. The browser must clear sensitive cookies/state, handle multiple tabs, and revalidate pages restored from BFCache when needed. Combine secure cookie attributes, session ID rotation, refresh-token rotation, appropriate cache policies, CSRF protection, and per-request authorization to protect the session lifecycle from login to termination.
