# Concurrent session: managing multiple simultaneous login sessions

Users may log into the same account across a laptop, phone, tablet, and multiple browsers. They may also open multiple tabs of the same application. Each case creates different interactions between cookies, the browser, and server-side session state. If an application does not manage concurrent sessions cleanly, users struggle to see where their account is active, and the system can suffer bugs during logout, password changes, token rotation, or access revocation.

**Concurrent sessions** refer to a situation where a single account has multiple valid authenticated sessions at the same time. An application must decide whether to permit multiple sessions, how to cap their count, how to track each session, and how to revoke one or all sessions when necessary.

This lesson belongs to the **Browser Sessions** chapter within `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`: analyzing boundaries between the browser, origins, cookies, and web applications; understanding Same-Origin Policy, CORS, and isolation mechanisms; and practicing XSS, CSRF, and clickjacking defense with CSP, Trusted Types, security headers, and empirical verification.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish between a tab, browser profile, device, and server-side authenticated session.
2. Describe how multiple tabs and multiple browsers handle cookies/sessions differently.
3. Choose policies permitting multiple sessions, capping session counts, or enforcing a single active session.
4. Design a server-side session registry to track, expire, and revoke individual sessions.
5. Protect session IDs, rotate after login/privilege elevation, and address session fixation.
6. Distinguish logging out the current device from logging out all devices.
7. Analyze race conditions when multiple tabs simultaneously refresh tokens or mutate session state.
8. Test multi-session scenarios using DevTools and separate browser profiles.

## 2. A tab is not the same as a login session

A common misconception is assuming each browser tab maps to a separate session. For cookie-authenticated apps, multiple tabs in the same browser profile typically share a cookie jar for matching hosts/domains and origins. Therefore, if tab A logs in and the server updates the session cookie, tab B can send the new cookie on its next request.

| Context | Typical cookies/storage used | Relationship to authenticated session |
| --- | --- | --- |
| Two tabs, same profile, same origin | Shared cookie jar; same-origin `localStorage` and IndexedDB are also shared | Usually share the same session cookie and server session. |
| Two windows, same profile | Usually share the cookie jar just like tabs | Not automatically two independent login sessions. |
| Two separate browser profiles | Separate cookie jars and storage | Can establish two independent server sessions for the same account. |
| Two different browsers | Separate cookie jars | Typically establish two independent sessions. |
| Private/incognito window | Separate storage from normal profiles; private windows in the same private session may share state per browser | Can create a separate session; data is typically deleted when the entire private session ends. |
| Two different devices | Separate cookie jar per device | Typically two independent sessions. |

`sessionStorage` is scoped per top-level browsing context (typically a tab), whereas cookies, `localStorage`, and IndexedDB follow different sharing rules. Never use `sessionStorage` to infer how many login sessions exist on the server.

### Example: logging in across two tabs

Suppose tab A and tab B both open `https://app.example.com` in one profile:

1. Tab A submits login credentials and the server creates session S1.
2. The server returns `Set-Cookie` for session S1.
3. The cookie is stored in the profile; when tab B sends its next request, the browser attaches that cookie too.
4. Both tabs typically operate under session S1.
5. If tab A logs out and the server revokes S1, tab B's next request must be rejected even though tab B has not been closed.

Conversely, if the user logs in using a different profile, that browser context has its own cookie jar. The server can create session S2 for the same user. That is the typical example of two concurrent authenticated sessions.

### A single profile can switch accounts

If a user logs into account B in a profile already holding account A, a cookie with the same name and scope can be overwritten. Open tabs for account A may send the new cookie on their next request and unexpectedly act under identity B. This is a source of **account/session confusion**.

Applications should:

- Clearly signal login or account-switching events.
- Rotate the session ID upon successful authentication and identity changes.
- Refresh UI state when the session changes; never assume an open tab still belongs to the previous account.
- Enforce authorization on the server per request, never trusting user IDs stored in JavaScript.

## 3. Server-side session model

Cookies should hold an opaque, random, unpredictable session identifier. The server uses that ID to look up the session record, identity, and access state.

Cookie example:

```http
Set-Cookie: __Host-session=OPAQUE_RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

Never place user IDs, roles, emails, lifetimes, or permission lists in directly modifiable form inside cookies without proper cryptographic integrity design. The opaque session pattern keeps authoritative state on the server.

### Session registry

A session table/collection can store fields such as:

| Field | Purpose |
| --- | --- |
| `session_id_hash` | Hash of the session token; avoids storing raw session IDs unnecessarily. |
| `user_id` | Account owning the session. |
| `created_at` | Session creation timestamp. |
| `last_seen_at` | Most recent activity, optionally throttled by a threshold to reduce constant writes. |
| `idle_expires_at` | Inactivity expiration timestamp. |
| `absolute_expires_at` | Absolute expiration timestamp. |
| `revoked_at` | Revocation timestamp; null if unrevoked. |
| `auth_time` | Timestamp of the user's most recent authentication. |
| `auth_strength` | Authentication strength, e.g., MFA present or recent re-authentication. |
| `device_label` | Human-readable label for the user, e.g., "Chrome on Windows"; not an authoritative identifier. |
| `user_agent_summary` | Abbreviated browser details to aid recognition. |
| `last_ip` or network metadata | Operational/risk signals; can change and require privacy consideration. |
| `token_family_id` | Related token group if using refresh-token rotation. |

Every authenticated request must verify that the session exists, has not been revoked, and has not exceeded its deadlines. Never check only cookie presence or JWT signature validity; verify the session/token remains permitted under current policy.

### Lifecycle model

```mermaid
stateDiagram-v2
    [*] --> Created: Login succeeds
    Created --> Active: Issue cookie
    Active --> Active: Valid request / update last_seen
    Active --> IdleExpired: Exceeds idle timeout
    Active --> AbsoluteExpired: Exceeds absolute lifetime
    Active --> Revoked: Logout / admin revoke / password change
    Active --> Rotated: Credential rotation
    Rotated --> Active: New credential confirmed
    IdleExpired --> [*]
    AbsoluteExpired --> [*]
    Revoked --> [*]
```

Server-side session state is the final source of truth. A cookie may remain in the browser while the session is revoked; the server must reject the request.

## 4. Policies for allowing concurrent sessions

No single policy fits every product. Choose based on data sensitivity, user workflows, and device management capabilities.

| Policy | Behavior | Advantages | Trade-offs |
| --- | --- | --- | --- |
| Allow multiple sessions | Any device can log into the same account | Convenient UX supporting multi-device work | Requires strong session listing and revocation controls. |
| Cap at N sessions | Keep at most N sessions; apply defined rule when exceeded | Limits active credentials | Must decide which session gets revoked and notify clearly. |
| Single active session | New login revokes the previous session | Useful for certain high-risk systems or shared-account prevention | Can disrupt users; prone to conflicts on concurrent logins. |
| Per device/app type | E.g., one mobile session and one desktop session | Suits products with per-device policies | Device classification is imperfect and needs maintenance. |
| Per organization/tenant | Limits scoped by workspace or tenant | Supports enterprise models | Must define policy boundaries and admin permissions clearly. |

### Allowing multiple sessions

This is the typical choice for consumer applications. The server creates a new session record for each independent login. Users can view active sessions and revoke unfamiliar devices.

### Capping at N sessions

When creating a new session pushes valid sessions past N, the server must apply a consistent rule, such as:

- Revoke the least recently active session.
- Reject the new login and prompt the user to manually revoke a session.
- Revoke the oldest session after notifying the user.

Never count sessions solely on the client. Two nearly simultaneous logins can both read the current count and both create sessions, exceeding the limit. Checks and creation/revocation must use server-side transactions, locks, or appropriate atomic operations.

### Single active session only

If policy mandates a single session, on a new login:

1. The server authenticates credentials.
2. In an atomic operation, revoke the user's active session.
3. Create the new session and issue the new cookie.
4. Requests from the old device are rejected on their next check.

If two logins happen concurrently, the server must ensure only one final winner survives per policy. Use transactions/row locks or user-level session versions/generations. Never rely on browser request arrival order.

Never treat "single session only" as a complete defense against account sharing. Users can keep logging back in, and attackers can cause disruption by triggering new logins. Combine rate limiting, MFA, alerts, and account recovery workflows.

## 5. Creating, rotating, and validating session IDs

### Generating unpredictable session IDs

Session IDs must be generated using a CSPRNG with high entropy (e.g., at least 128 random bits; 256 bits is a common choice), containing no guessable identifying info. Never generate IDs from timestamps, user IDs, emails, or counters.

The server should store a hash of the ID when architecture permits. When a request arrives:

1. Read the session cookie from the request.
2. Hash/look up the ID in the session registry.
3. Verify it exists, is unrevoked, and is neither idle- nor absolute-expired.
4. Verify the account is active and the session holds appropriate privileges.
5. Only then attach the principal/session to the request context.

Never write raw session IDs or cookie values to logs. For tracing, use an internal session record ID or correlation ID that cannot serve as a credential.

### Rotating on login and privilege elevation

Session IDs must change when:

- The user logs in successfully.
- The user completes MFA or an additional verification step.
- The session's privileges or authentication level increase.
- The user changes their password or recovers their account per policy.

This mitigates session fixation: an attacker trying to force a victim to use a session ID the attacker already knew prior to login. After authentication, the old session must be invalidated and a new cookie issued.

### Do not trust device signals as proof of identity

IP addresses, `User-Agent` strings, approximate location, and device names help users spot unfamiliar sessions, but they are not strong authentication factors:

- IPs change across mobile networks, VPNs, or NAT.
- Multiple users can share one IP.
- `User-Agent` strings can be spoofed or change after browser updates.
- Overly granular fingerprinting introduces privacy risks and still does not guarantee unique identification.

Do not automatically revoke sessions solely because an IP changed unless the product has a tailored risk policy. Use these signals to trigger re-authentication or alerts per an evaluated risk model.

## 6. Session expiration: idle timeout and absolute lifetime

Two time bounds must be distinguished:

- **Idle timeout:** the session expires if no valid activity occurs within a defined period.
- **Absolute lifetime:** the session expires after a maximum total time since creation, even if the user remains active.

Policy examples:

| Account/action type | Illustrative idle timeout | Illustrative absolute lifetime |
| --- | --- | --- |
| Standard content application | 30 minutes | 7 days |
| Administrative application | 15 minutes | 8 hours |
| Payment/credential-change actions | Require timely re-authentication | Do not rely solely on an open session |

These numbers are examples only; real lifetimes must reflect risk, product needs, and organizational policy.

Never update `last_seen_at` for meaningless background requests or infinitely polling tabs. Define which requests count as user activity and throttle updates by a threshold to reduce load. For sensitive operations, require recent re-authentication rather than extending every session.

Cookie `Max-Age` and server-side session expiry must work together. If the cookie outlives the server session, requests may receive `401`/login redirects even though the cookie persists. That is valid behavior when the server has revoked or expired the session.

## 7. Logging out one session vs. logging out all sessions

These are two distinct operations:

### Logging out the current device

When the user clicks "Log out":

1. The server authenticates the current session.
2. The server marks the current session revoked or deletes the record per policy.
3. The server sends an expired cookie with matching name and scope.
4. Other devices/sessions belonging to the user stay active.

Example:

```http
Set-Cookie: __Host-session=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
```

Deleting a cookie affects only the current browser. Server-side revocation invalidates the credential if copies exist elsewhere.

### Logging out all sessions

When the user selects "Log out of all devices" or changes their password per policy:

1. The server revokes all active sessions for the user.
2. Revoke associated refresh-token families or related credentials.
3. Increment the user's session generation/version if used by the architecture.
4. Send notifications or log appropriate security events.
5. Sessions on other devices are rejected on their next request or upon receiving revocation signals.

Cookies cannot be remotely deleted directly from an offline device. The server must ensure old cookies are no longer accepted when that device reconnects.

### Listing logged-in devices

A session management UI should expose just enough information:

- Normalized browser/device name.
- Login timestamp and most recent activity timestamp.
- Approximate location or masked IP only if genuinely needed and disclosed in privacy notices.
- "Current session" label.
- Individual session revoke buttons and a revoke-all button.

Never expose raw session IDs, refresh tokens, cookies, or reusable identifiers. Session management APIs must authenticate the owning user and authorize server-side; cookie-authenticated revocation actions require CSRF protection.

## 8. Refresh-token rotation and concurrent requests

Applications may pair short-lived access tokens with longer-lived refresh tokens. When a refresh token is used, the server issues a new token and invalidates the old one. This helps detect copied tokens if an old token is reused.

### Problem when multiple tabs refresh simultaneously

Suppose tab A and tab B both hold refresh token `R1`:

1. Tab A sends `R1`; the server validates it and issues `R2`.
2. Tab B nearly simultaneously sends `R1`.
3. If the server already marked `R1` used, request B may be flagged as reuse.
4. The system may revoke the entire token family, logging the user out despite no attacker being present.

This is a real-world race condition in multi-tab applications.

### Reducing race conditions

- Use a client-side single-flight/lock mechanism so only one refresh runs per profile at a time.
- Other tabs wait for the refresh result or receive synchronization signals via `BroadcastChannel`/an equivalent mechanism.
- The server executes rotation using transactions or atomic compare-and-swap.
- Define policy for nearly simultaneous duplicate requests; idempotency or a narrow grace window may be supported by design, without disabling reuse detection.
- When true reuse is detected, revoke the token family and require re-authentication.

Client-side locks are not a sufficient security boundary because clients can be modified or requests can arrive from another device. The server must still guarantee atomicity and accurate token state.

### JWTs and session revocation capability

A validly signed JWT access token can still be accepted until expiration if the server performs no state lookup or session check. Therefore, "logout all" does not automatically revoke already-issued JWTs.

| Model | How revocation works | Trade-offs |
| --- | --- | --- |
| Opaque server-side session | Mark session record revoked | Requires session store or consistent cache lookup on request authentication. |
| Short-lived access JWT + server-side refresh token | Revoke refresh token; access token expires quickly | Window exists where old access token remains valid. |
| JWT + session/version check | Compare version claim against server user/session state | Sacrifices partial statelessness; requires cache invalidation design. |
| JWT denylist | Look up revoked `jti` or token identifier | List must be retained until token expiry; requires size and consistency control. |

Never store refresh tokens in `localStorage` merely to share them across tabs. For cookie-based browser apps, consider `HttpOnly; Secure; SameSite` cookies with proper CSRF protection. If using bearer tokens in JavaScript, carefully assess XSS risk and token lifetimes.

## 9. Concurrent sessions and security risks

### Session fixation

If the session ID is not rotated after login, an attacker may try to make the victim use a pre-known ID. Rotate IDs after authentication, MFA, and privilege elevation; invalidate old IDs.

### Session hijacking

If a session cookie is stolen via malware, malicious extensions, XSS, or logs, an attacker can use the session independently of the victim's active tabs. Use HTTPS, `Secure`, `HttpOnly`, `SameSite`, sensible lifetimes, rotation, and revocation capability.

### XSS

`HttpOnly` prevents JavaScript from directly reading cookies, yet XSS scripts can still issue requests within an active session. Protect the DOM with output encoding, safe APIs, CSP, and Trusted Types as appropriate; also enforce server-side authorization.

### CSRF

Browsers automatically send cookies per scope and policy. Every concurrent session can be abused if state-changing endpoints skip CSRF checks. Use tokens, `Origin`/Fetch Metadata validation, and `SameSite` as defense-in-depth; never use `GET` for state changes.

### Session-listing information leaks

A `/sessions` endpoint can reveal devices, IP addresses, activity times, or private metadata. Allow users to view only their own sessions, never accepting arbitrary user IDs from the client to query. Never return credentials or reusable identifiers.

### Unsynchronized revocation across nodes

If session stores/caches are replicated across multiple nodes, one node may still accept a recently revoked session due to stale cache. Define maximum acceptable stale-state windows, invalidation mechanisms, and consistency levels for security operations. For "logout all" or emergency revocations, never rely on long-TTL caches without revocation propagation.

## 10. Reference architecture

A session registry architecture can be organized as follows:

```mermaid
flowchart TD
    B1["Browser profile A"] -->|"Cookie S1"| API["Application/API"]
    B2["Browser profile B"] -->|"Cookie S2"| API
    M["Mobile device"] -->|"Cookie S3"| API
    API --> AUTH["Session validation"]
    AUTH --> STORE[("Session registry")]
    STORE --> POLICY["Expiry / revoke / concurrency policy"]
    POLICY --> AUTH
    UI["Active sessions page"] --> API
    UI -->|"Revoke one / revoke all"| API
```

Each independent login creates a new session record per policy. The API authenticates cookies against the registry. The session management page queries records for the current user and submits revoke requests; the server verifies ownership, updates state atomically, and publishes invalidation signals to relevant nodes.

### Session validation pseudocode

```js
async function authenticateRequest(request) {
  const rawSessionId = readCookie(request, '__Host-session');
  if (!rawSessionId) return null;

  const sessionIdHash = hashSessionId(rawSessionId);
  const session = await sessionStore.findByHash(sessionIdHash);
  if (!session) return null;
  if (session.revokedAt) return null;
  if (Date.now() >= session.idleExpiresAt) return null;
  if (Date.now() >= session.absoluteExpiresAt) return null;

  const user = await userStore.findById(session.userId);
  if (!user || user.disabled) return null;

  return { user, session };
}
```

This is illustrative pseudocode; handle clock sources, atomic updates, store errors, caching, and threshold-based `last_seen_at` updates. Never send the session object or raw ID to the client.

### Single-session revocation pseudocode

```js
async function revokeSession(currentUser, targetSessionRecordId) {
  const target = await sessionStore.findByRecordId(targetSessionRecordId);

  if (!target || target.userId !== currentUser.id) {
    throw new Error('Session does not exist or is unauthorized');
  }

  await sessionStore.revokeAtomically(target.id, {
    revokedAt: new Date()
  });

  await publishSessionRevocation(target.id);
}
```

Real endpoints must enforce authentication, authorization, and CSRF protection if cookie-based. The record ID exposed to the UI is not a session credential; the server must still verify the user owns that record before revoking.

## 11. Practice: verifying multiple sessions in the browser

Practice with test accounts in a local/staging environment you control. Never use production accounts or share real cookies/tokens.

### 11.1. Prepare two browser contexts

Open the same application in:

- Browser profile A (e.g., primary profile).
- Browser profile B or a different browser.

Log into the same test account in both profiles. Open DevTools → **Application/Storage → Cookies** and observe the session cookie in each profile. The two profiles have separate cookie jars; session ID values generally differ when the server creates independent sessions.

### 11.2. Test multiple tabs in the same profile

1. Open tab A and tab B on the same origin in profile A.
2. Log in on tab A.
3. Reload tab B and inspect request `Cookie` headers in **Network**.
4. Check whether the server resolves the same session record.
5. Log out on tab A; attempt an API request from tab B.

Expected: both tabs typically share the cookie jar and session. After the server revokes the session, subsequent requests from tab B are rejected even if the old UI has not updated yet.

### 11.3. Test revoking a single session

If the application has a session management page:

1. Log in on profile A and profile B.
2. Open the session list in profile A.
3. Revoke the session corresponding to profile B.
4. Send an API request from profile B.
5. Confirm the server rejects profile B's session while profile A continues working.

Do not identify sessions solely by IP or `User-Agent`; use device labels and metadata to help the user, while binding revocation to the server-side session record.

### 11.4. Test logout all

1. Log in on at least two profiles.
2. Select "Log out of all devices".
3. Send new requests from both profiles.
4. Confirm all session records are revoked or their generation/version is no longer valid.
5. Verify that old cookies may still sit in the browser yet are rejected by the server.

### 11.5. Test refresh race conditions

In a test environment with refresh-token rotation:

1. Open two tabs sharing a profile.
2. Trigger refreshes nearly simultaneously by expiring the access token or using a controlled test tool.
3. Observe refresh requests, responses, and token-family state.
4. Determine whether a legitimate refresh accidentally logs out the other tab.
5. Verify how the server handles atomic rotation, duplicate requests, and reuse detection.

Never diagnose a race solely from two requests having close timestamps. Cross-reference server-side transactions/state transitions. Duplicate requests from network retries must be handled per idempotency design, while reuse of stolen tokens must still be detected.

### 11.6. Evidence to record

| Evidence | What to observe |
| --- | --- |
| Cookies in profile A/B | Separate cookie jars and corresponding session cookies. |
| Requests from two tabs in the same profile | Cookies/session records typically match. |
| Server session registry | Each independent login creates a record; active/revoked states are clear. |
| Logout one session | Only the target record is revoked; other sessions remain active. |
| Logout all | All sessions belonging to the user are revoked; subsequent requests are rejected. |
| Concurrent refresh | Atomic rotation, duplicate/race handling, and reuse detection per policy. |

## 12. Concurrent session design checklist

| Item | Question | Expected outcome |
| --- | --- | --- |
| Session definition | Are tabs, profiles, devices, and server sessions clearly distinguished? | Product docs explicitly state how each independent login creates/restores sessions. |
| Concurrency policy | Allow multiple, cap at N, or single session? | Clear rules, handling concurrent logins and user notifications. |
| Session ID | Are IDs random and opaque? | CSPRNG, sufficient entropy, no PII or guessable data. |
| Cookies | Do cookies have `Secure`, `HttpOnly`, `SameSite`, and proper scope? | Prefer host-only and `__Host-` for appropriate session cookies. |
| Rotation | Do IDs rotate after login/MFA/privilege elevation? | Old session invalidated, new cookie issued. |
| Expiry | Are idle timeout and absolute lifetime enforced? | Server validates both on requests. |
| Registry | Do records track sessions and revocation status? | Server is the validity authority. |
| Logout | Are current-session logout and logout-all clearly separated? | Server-side revocation, matching-scope cookie deletion, consistent invalidation. |
| Refresh | Do concurrent multi-tab refreshes cause races? | Atomic rotation, client sync, and controlled reuse detection. |
| CSRF/XSS | Are session management endpoints protected? | Independent CSRF protection and XSS defenses. |
| Privacy | Is device/IP metadata over-collected? | Collect only what is necessary, display transparently, and enforce retention limits. |
| Distributed systems | Do revocations propagate to all nodes? | Defined invalidation mechanism and bounded stale-state window. |
| Audit | Are logins, revocations, and anomalous refreshes logged? | Logs contain no raw session IDs/tokens. |

## 13. Self-check questions

1. Why do two tabs in the same browser profile typically share a session cookie, whereas two separate browser profiles can hold two independent sessions?
2. How does `sessionStorage` differ from cookies and `localStorage` across multiple tabs?
3. What are the trade-offs between a multi-session policy and a single-session policy?
4. Why must session IDs be rotated after login and privilege elevation?
5. How does logging out the current session differ from logging out all sessions? Why does deleting a cookie in one browser not revoke copies on other devices?
6. Why are IP addresses and `User-Agent` strings not reliable session identifiers?
7. How can two tabs refreshing the same refresh token create a race condition? How must the server protect rotation?
8. Why can a validly signed JWT still be accepted after a user clicks "logout all"?
9. What XSS risk does `HttpOnly` mitigate, and what actions does it fail to block?
10. How do you prove a session has been revoked on the server even when the cookie remains visible in DevTools?

**Completion criteria:** learners can distinguish tabs/profiles/devices from server sessions, choose appropriate concurrent-session policies, design consistent registries and revocation lifecycles, safely handle concurrent logout/refresh operations, and provide evidence from multiple browser contexts alongside server-side state.
