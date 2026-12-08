# Session rotation — replacing session IDs at the right time to protect sessions

> **Chapter:** Browser Sessions  
> **Objective:** Understand what session rotation is, why it is needed to prevent session fixation, when to rotate session IDs, how to safely invalidate old IDs, how to handle concurrent requests, and how to synchronize sessions in multi-server systems. This lesson focuses on browser-sent session cookies and server-managed session state.

## 1. What is session rotation?

When a user logs in, the browser typically sends a cookie containing a session ID. The server uses this ID to look up session state, such as the current user, authentication time, and granted permissions.

**Session rotation** is the process of replacing the current session ID with a new ID while selectively carrying forward valid session state and invalidating the old ID. The cookie in the browser is updated via a `Set-Cookie` header so subsequent requests use the new ID.

Example:

```text
Before login:
  Cookie: session_id=anonymous-id
  Server: anonymous session

After successful login:
  Cookie: session_id=new-random-id
  Server: new authenticated session
  old anonymous-id: revoked
```

The new ID must be generated using a cryptographically secure pseudorandom number generator (CSPRNG). Do not take the old ID and append a username, timestamp, or fixed string. Rotation creates a **new session credential**, rather than merely renaming a cookie.

Distinguish three operations:

| Operation | What changes? | Purpose |
| --- | --- | --- |
| **Session rotation** | The session ID changes; the old ID is revoked | Prevents fixation and limits the impact of old credentials |
| **Session renewal/extension** | Lifetime or expiration timestamp is updated | Keeps the session alive per idle/absolute timeout policy |
| **Cookie refresh** | Browser receives an updated cookie or cookie attributes | Synchronizes cookie expiry/scope; does not necessarily change the session ID |

Extending a cookie while keeping the same session ID is **not** rotation.

## 2. Why must the session ID be rotated after login?

A session ID is a bearer credential: anyone who obtains a valid ID and sends a request under matching conditions can be recognized by the server as that session. If an attacker knows the ID before the victim logs in, keeping the same ID after authentication can let the attacker use that ID to access the logged-in session.

This is **session fixation**:

```mermaid
sequenceDiagram
    participant A as Attacker
    participant V as Victim / Browser
    participant S as Server
    A->>S: Obtain or know session ID X
    A-->>V: Cause browser to use ID X
    V->>S: Log in with Cookie: X
    S-->>V: Login succeeds but keeps X
    A->>S: Request with Cookie: X
    S-->>A: May be recognized as the authenticated session
```

Proper rotation breaks that link:

```mermaid
sequenceDiagram
    participant V as Victim / Browser
    participant S as Server
    participant DB as Session store
    V->>S: Log in with Cookie: X
    S->>DB: Verify credentials
    S->>DB: Create new session Y
    S->>DB: Revoke X
    DB-->>S: Rotation complete
    S-->>V: Set-Cookie: session_id=Y
    V->>S: Next request with Cookie: Y
    S->>DB: Validate Y
    DB-->>S: Session Y valid
```

The critical point is that **the old ID must no longer represent the authenticated session**. Issuing `Set-Cookie` with a new ID while still accepting the old ID is incomplete rotation.

## 3. When is rotation needed?

Rotate the session ID at trust-boundary or privilege-level transitions:

| Event | Should rotate? | Reason |
| --- | --- | --- |
| Successful login | **Yes** | Transitions from anonymous to authenticated; prevents fixation |
| Completing MFA or step-up authentication | Usually yes | The session has just reached a higher assurance level |
| Privilege escalation from user to admin | **Yes** | An older credential should not automatically inherit new privileges |
| Switching accounts or entering impersonation | **Yes** | Separates identities and permission scopes |
| Account recovery / post-incident password change | **Yes**, and consider revoking other sessions | Old credentials may have been exposed |
| Risk detection or compromised device | Per incident response policy | Replaces credentials and revokes suspect sessions |
| Normal idle timeout extension | Not necessarily | Extending lifetime does not change trust level |
| Every data-read request | No | Causes races, system load, and multi-tab synchronization issues |

Do not rotate the ID on every request. Rotation should be tied to **specific security events**, not a request counter. Rotating continuously can cause parallel tabs or requests to overwrite each other's cookies, producing random, hard-to-recover errors.

## 4. Safely migrating session state

During rotation, the server often needs to preserve some valid session data, such as:

- Language and UI preferences.
- Verified non-sensitive cart ID or workflow state.
- Post-login navigation target, if validated against an allowlist.

Do not blindly copy the entire anonymous session state into the authenticated session. Client-controlled or pre-authentication data could contain:

- Self-assigned permissions or roles.
- Unallowlisted redirect URLs.
- Old CSRF tokens.
- Stale identity or authentication state.
- Unvalidated data capable of triggering business-logic flaws.

A safe approach:

1. Authenticate the user and any MFA/step-up conditions.
2. Create a new session with a fresh random ID.
3. Build the new state from server-verified data; carry over only allowlisted fields.
4. Generate a new CSRF token or bind the token to the new session.
5. Revoke the old ID within the same logical transaction.
6. Only after rotation succeeds, send the new cookie to the browser.

If creating the new session fails, the old ID must never unexpectedly gain extra privileges. If revoking the old ID fails, treat it as a rotation error and do not confirm login completion in an inconsistent state.

## 5. Operation ordering and atomicity

For server-side session stores, rotation should be designed so the server has no intermediate window where both old and new IDs are accepted with ambiguous privileges.

A conceptual model:

```text
BEGIN TRANSACTION
  verify old session and authentication state
  generate new ID using CSPRNG
  write new session with verified state
  mark old ID as revoked
COMMIT

After commit:
  send Set-Cookie containing new ID
```

If the session store supports transactions, use a transaction or equivalent atomic operation to create the new session and revoke the old one. If using a distributed cache, ensure proper consistency so every instance recognizes that the old ID has been revoked.

**Do not revoke the old ID before you can ensure the new ID can be created**, if doing so could lock the user out with no recovery path. Conversely, do not keep both IDs active with equivalent privileges for a long period merely to avoid synchronization errors.

Actual design depends on the session store and framework. Use the framework's built-in regenerate/rotate API when available, then verify revocation and cookie behavior in a test environment.

## 6. Server-side rotation implementation pattern

The snippet below is **Node-style pseudocode** illustrating the contract between the session service and the cookie response. Function names vary by framework:

```js
async function completeLogin(req, res, user) {
  // 1. User authentication must already be completed before calling this.
  // 2. Carry over only allowlisted, non-sensitive data.
  const safeState = {
    locale: validateLocale(req.session?.locale),
    cartId: await verifyCartOwnership(req.session?.cartId),
  };

  // rotate() must create a new ID and revoke the old ID via an
  // atomic operation or equivalent consistency mechanism.
  const newSession = await sessionStore.rotate({
    oldSessionId: req.session?.id,
    userId: user.id,
    authLevel: "password",
    state: safeState,
  });

  // Issue the cookie only after rotation has succeeded.
  res.setHeader("Set-Cookie", serializeCookie(
    "__Host-session",
    newSession.id,
    {
      path: "/",
      secure: true,
      httpOnly: true,
      sameSite: "Lax",
    }
  ));

  res.statusCode = 204;
  res.end();
}
```

This is not a complete copy-paste implementation: `sessionStore.rotate`, `serializeCookie`, and validation helpers are illustrative APIs. In real applications:

- Authenticate credentials before elevating the session.
- Source carried-over data only from controlled origins.
- Never let the client specify the new session ID.
- Bind CSRF state to the new session and invalidate old tokens.
- Handle transaction errors, timeouts, and retries explicitly.
- Ensure the new cookie has scope and flags suited to the application.

If using Express with session middleware, check your middleware version's documentation for session regeneration methods. Do not manually assign a new ID onto the session object if the framework requires its own save, destroy, or regenerate lifecycle.

## 7. New cookies must keep security attributes

After rotation, the server must resend the session ID cookie with required attributes. Host-only cookie example:

```http
Set-Cookie: __Host-session=NEW_RANDOM_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

| Attribute | Why is it still needed after rotation? |
| --- | --- |
| **Secure** | Session ID is sent only over HTTPS connections per cookie rules |
| **HttpOnly** | JavaScript cannot directly read the session cookie value |
| **SameSite** | Reduces browser cookie transmission in certain cross-site contexts |
| **Host-only / __Host-** | Restricts the cookie to the exact host, avoiding unnecessary broad domain sharing |
| **Path=/** | Sets transmission scope to match the full application on the host |

Rotation does not fix a weak cookie configuration. If the old cookie lacked `HttpOnly` or had an overly broad `Domain`, changing only the ID without fixing flags leaves those risks intact.

If the old cookie had a different scope, deleting the old cookie must match the name, `Domain`/host scope, and `Path` originally used. A host-only cookie and a `Domain` cookie with the same name can coexist as two distinct cookies; deleting with the wrong scope can leave the old cookie in the browser.

## 8. CSRF tokens must also synchronize with session rotation

Many applications generate CSRF tokens bound to the session ID or session state. When the session changes, old tokens should not remain accepted indefinitely.

Proper flow:

1. A new session is created.
2. The server generates a new CSRF token or securely derives one from the new session.
3. Forms and frontends receive the new token over an authenticated channel.
4. The server rejects tokens bound to revoked sessions.

If rotation replaces only the cookie while the frontend holds an old CSRF token, the next `POST` request may be rejected. This is a common synchronization bug during AJAX logins or when multiple tabs are open.

Never put CSRF tokens in URLs. If using the synchronizer token pattern, keep the token in HTML or an appropriate response body and validate it on the server. If using double-submit cookies, clearly understand cookie attributes, host scope, and how the token is bound to the session.

A CSRF token is not a session ID. Never reuse a single value for both purposes.

## 9. Concurrent requests, multiple tabs, and response races

Rotation often occurs while the application has multiple requests in flight. For example, a login tab sends a profile update simultaneously with a dashboard refresh; an older response may arrive after the login response and overwrite the cookie with the old ID.

Common situations:

- Two requests simultaneously try to rotate the same old session.
- A request sent before login completes after the session has been elevated.
- A slow response carrying an old `Set-Cookie` arrives after the response carrying the new ID.
- Two tabs simultaneously trigger logout/login or account switching.

### Why are stale responses dangerous?

The browser updates cookies whenever it receives `Set-Cookie`. If a late-arriving response resets the old cookie, the browser may send the revoked ID on subsequent requests. This can log the user out or trigger session errors.

The server must still reject the revoked old ID; never restore an old ID just to "fix" the error. To minimize races:

- Perform rotation on controlled state-transition endpoints.
- Serialize auth/rotation operations for the same session if the architecture requires it.
- Never allow responses from pre-authentication requests to emit an old session `Set-Cookie`.
- Use session version/generation or revoked status to recognize stale requests.
- After rotation, the client may wait for completion and reload session data using the new ID.
- Across multiple tabs, broadcast login/logout/rotation signals via an appropriate sync mechanism, without passing session IDs over `BroadcastChannel` or storage.

Races cannot be solved by rotating the ID on every request; doing so usually increases collision probability.

## 10. Session rotation in multi-instance systems

When an application runs multiple servers behind a load balancer, the first request may hit instance A and the next request instance B. If each instance keeps sessions in local memory, instance B may not know the new ID or the old ID's revocation status.

Architectural requirements:

- A shared session store or consistent session synchronization mechanism.
- Rotation writes the new ID and revokes the old ID as an atomic/transactional operation whenever possible.
- Every instance checks revoked status and expiry before accepting a session.
- Local caches must use proper invalidation/versioning; never keep trusting stale records after rotation.
- Logging and audits record rotation events without logging raw session IDs.

Sticky sessions can reduce cross-instance routing, **but do not replace** a shared session store and consistent revocation. Instances can restart, users can switch networks, or load balancers can reroute traffic.

### Storing hashed session IDs

With high-entropy random session IDs, the server can store a hash or HMAC of the ID in the session store and use the hashed value for lookups. If the database is read without authorization, attackers cannot directly extract bearer IDs from records. This design requires consistent lookup-key derivation, rotation, and revocation; never use weak hashes or predictable session IDs.

## 11. Are session ID rotation and refresh-token rotation the same?

They share the goal of replacing old credentials with new ones, but they are not the same mechanism:

| Session ID rotation | Refresh-token rotation |
| --- | --- |
| Replaces the browser/server-side session ID | Replaces the refresh token used to issue new access tokens |
| Typically occurs at login, privilege elevation, identity switch, or risk response | Typically occurs each time the refresh token is used |
| Server manages session state and revokes the old ID | Authorization server manages token family/rotation state |
| Cookie may carry the new session ID | Refresh token may reside in a cookie or other storage depending on architecture |

With refresh-token rotation, the server typically issues a new refresh token and invalidates the used token. If an old token is reused, it may indicate token theft; the system can revoke the entire token family per policy.

Do not mechanically apply refresh-token rotation to every web session request. Choose the mechanism suited to the credential type and authentication model in use.

## 12. Logout, password change, and revoking other sessions

Rotation replaces the current ID. Some events require a broader scope: revoking other active sessions.

| Event | Recommended action |
| --- | --- |
| User logs out on current device | Revoke current session, delete current cookie |
| Password change | Revoke or require re-authentication for other sessions per policy |
| Account locked or suspected compromise | Revoke all related sessions |
| User selects "log out of all devices" | Revoke all sessions/token families for the account |
| Admin privilege elevation | Rotate current session and record audit event |

To revoke multiple sessions, the server must associate sessions with a user ID or an account-level `session version`. When the account version increments, sessions carrying older versions can be rejected. This mechanism works well in multi-instance systems but must account for caches and propagation delay.

Never expose session IDs in logs or management APIs for users to identify devices. Use a separate session/device identifier that is not a bearer credential, or display safe metadata such as login time and device type.

## 13. Practice: verifying session rotation

Perform this on a local or staging application you control, using test accounts. Never copy real session IDs into documentation, chats, or screenshots.

### Step 1 — Record the pre-login session

1. Open DevTools → **Network** and **Application/Storage**.
2. Open the login page while unauthenticated.
3. Note the cookie name, scope, and flags; record only that an ID exists, never storing the raw value.
4. If the application does not create an anonymous session, note that state.

### Step 2 — Log in

1. Log in successfully.
2. Select the login response in **Network**.
3. Check whether the response contains `Set-Cookie` with a new session ID.
4. Compare values locally in DevTools if needed without capturing or sharing the values.
5. Verify the new cookie has `Secure`, `HttpOnly`, `SameSite`, and appropriate host scope.

**Expected:** The post-login session ID differs from the pre-login ID if an anonymous session existed; the server no longer accepts the old ID as an authenticated session.

### Step 3 — Replay the old ID in a test environment

If the application has server-side test utilities or an integration environment, attempt a request with the old ID held safely in test memory. The server must reject it or treat it as a revoked anonymous session, never returning account data.

Never place the old ID in URLs or logs to conduct this test. Use a local test HTTP client and protect its output.

### Step 4 — Verify the CSRF token

After logging in, load a form or mutation request and retrieve the new CSRF token. Attempt to use the old session's token in a test request; the server should reject it if tokens are bound to rotated sessions.

### Step 5 — Verify logout

Log out, verify the server revokes the session, and verify the response deletes the cookie with matching scope. Retry the session ID after logout from the test environment; the server must reject it.

### Step 6 — Check races across tabs

1. Open two tabs sharing the same test session.
2. Trigger a slow request in tab A.
3. Perform login/rotation/logout in tab B.
4. Let tab A's slow response finish.
5. Observe whether the cookie gets overwritten with the old ID and how the server handles the stale request.

Expected outcome: the old ID is not resurrected; the client may need to reload or log in again, but the server never grants privileges to a revoked credential.

## 14. Common implementation errors

| Error | Risk | Fix |
| --- | --- | --- |
| Keeping the same ID after login | Session fixation | Regenerate ID after authentication |
| Issuing a new cookie ID while accepting the old ID indefinitely | Old credential remains usable | Revoke old ID immediately via a consistent flow |
| Copying the entire anonymous session to the authenticated session | Client-controlled data can carry into new privileges | Carry over only allowlisted and verified fields |
| Not rotating the CSRF token | Old token keeps working or frontend breaks | Bind token to the new session and reissue |
| Rotating ID on every request | Races, tabs overwriting cookies, and increased load | Rotate on security events |
| Updating only the cookie, not the session store | Browser has new ID unknown to server, or old ID remains valid | Synchronize server-side rotation and revocation |
| Using per-instance local memory sessions | Requests routed to another instance lose the session | Shared store or reliable sync mechanism |
| Stale response overwrites new cookie | User reverts to a revoked ID | Coordinate auth transitions and prevent stale responses from emitting `Set-Cookie` |
| Failing to handle errors between creating new and revoking old | Both IDs valid or session lost | Transactions/atomic operations and recovery flow |
| Treating rotation as logging out all devices | Other sessions may remain active | Manage per-account sessions and revoke per policy |

## 15. Session rotation implementation checklist

- Generate new IDs with a CSPRNG; never allow client-chosen IDs.
- Rotate immediately after successful login and when privilege/identity changes.
- Carry forward only verified and allowlisted session state.
- Issue a new CSRF token or rebind the token to the new session.
- Revoke the old ID; do not keep old and new credentials active in parallel with equivalent privileges outside intentional design.
- Update the cookie with secure flags and scope; avoid unnecessarily broad `Domain` attributes.
- Perform rotation and revocation atomically or consistently in the session store.
- Handle concurrent requests, multiple tabs, and late `Set-Cookie` responses.
- Synchronize state across instances and caches.
- Enforce idle timeout, absolute timeout, logout/revocation, and audit events.
- Distinguish session ID rotation from refresh-token rotation.
- Test fixation, old-ID replay, stale CSRF tokens, logout, and race conditions.

## 16. Self-check questions

1. How does session rotation differ from cookie refresh and session extension?
2. How does session fixation occur if the server keeps the same ID after login?
3. Why must a new ID be generated with a CSPRNG and the old ID revoked?
4. What events other than login should trigger rotation?
5. Why should a session ID not be rotated on every request?
6. Why should an anonymous session not be copied wholesale into an authenticated session?
7. How must CSRF tokens change when a session is rotated?
8. How can a late-arriving stale response affect a newly rotated cookie?
9. Why are a shared session store and atomic revocation important in multi-instance systems?
10. How does session ID rotation differ from refresh-token rotation?

**Takeaway:** Session rotation replaces a session's bearer credential with a new random ID at trust-boundary transitions. To prevent session fixation, the server must create a new session, carry over only verified state, refresh CSRF tokens, revoke the old ID, and send the new cookie with proper flags. Rotation must be consistent across the session store and handle concurrent requests, multiple tabs, and multiple instances. Swapping a cookie in the browser without revoking the old credential on the server is not secure rotation.
