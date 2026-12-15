# Session Expiry

> **Chapter:** Session  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Authentication session lifetimes, idle timeout, absolute timeout, session identifier renewal and rotation, token expiry, session revocation, and handling session state in distributed systems.

## 1. What Is Session Expiry?

**Session expiry** is the point in time or condition at which an authentication session is no longer accepted for accessing resources. After a user logs in successfully, an application typically creates a session to maintain the authenticated state across multiple requests. A session should not live indefinitely: it needs limits based on time, activity, risk, and system policy.

For example, an employee logs into an admin portal at 9:00 AM. If they leave their computer idle, the system may require re-login after 15 minutes of inactivity. Even with continuous use, the session may be forced to end after 8 hours to cap how long a stolen cookie remains valuable.

Session expiry helps reduce the **exposure window of a compromised session** and limits how long an old authentication state continues to be accepted. It is one control layer in the session lifecycle alongside initial authentication, authorization, revocation, and token protection.

### Learning Outcomes

After this lesson, learners can:

- Distinguish idle timeout, absolute timeout, and token lifetimes.
- Design expiration and renewal rules for web, mobile app, and API sessions.
- Explain how cookies, session stores, and refresh tokens participate in the session lifecycle.
- Handle logout, password changes, credential revocation, and session hijacking incidents.
- Identify clock, cache, race condition, and session-update bugs in distributed systems.
- Build tests verifying that expired sessions cannot continue accessing resources.

## 2. Sessions Should Not Live Forever

A session is typically bound to an authenticated principal and contains or references state such as:

- Random session ID.
- Account/principal ID.
- Creation time and most recent activity time.
- Absolute expiration time.
- Authentication level or method completed.
- Revocation status, device, or required context.

The client usually only holds a session identifier in a cookie or an equivalent token. The server looks up the session state or verifies the token to decide whether the request may proceed.

If a session has no bounds, a stolen cookie could survive long after the user leaves the machine, changes roles, or leaves the organization. Expiration reduces risk, though it does not replace proactive revocation when an incident is detected.

### Three Distinct Questions

1. **Is the session still within its lifetime?** Check idle and absolute expiry.
2. **Is the session still accepted by the system?** Check revocation status, account status, credentials, and policy.
3. **Is the session authorized to perform this action?** Check authorization for the specific resource.

An unexpired session can still be revoked. An active session also does not automatically grant admin privileges or permission to read all data.

## 3. Two Basic Types of Timeouts

### Idle Timeout — Expiration Due to Inactivity

**Idle timeout** limits how long a session is kept without qualifying activity from the user. If the last valid activity timestamp is 10:00 and the idle timeout is 20 minutes, the session expires at 10:20 if no newly recognized activity occurs.

Idle timeout reduces the risk of sessions abandoned on shared machines or unlocked devices. However, what counts as activity must be defined:

- Genuine user-initiated requests may update last activity.
- Background polling, auto-refresh, telemetry, or automated requests do not necessarily prove the user is present.
- Read-only requests to a resource should not necessarily extend a privileged session.
- Activity from an attacker using a stolen cookie can also keep a session alive if the server trusts every request.

Therefore, the system should classify meaningful activity rather than automatically extending the session on any request.

### Absolute Timeout — Hard Maximum Lifetime

**Absolute timeout** limits the total lifetime of a session counted from creation or from the most recent authentication per policy. Continuous activity cannot extend the session past this limit.

For example, a session created at 09:00 with an 8-hour absolute timeout ends no later than 17:00. If the user is active at 16:59, the idle timeout may refresh, yet absolute expiry remains 17:00.

Absolute timeout forces periodic reauthentication and bounds how long a stolen session identifier can be used. It is especially useful for privileged accounts, sensitive data, and shared devices.

### Comparison

| Property | Idle timeout | Absolute timeout |
|---|---|---|
| Measured from | Most recent valid activity | Session creation or original authentication |
| Can be refreshed? | Yes, upon policy-accepted activity | No, unless a new session is created after reauthentication |
| Goal | Terminate abandoned sessions | Cap total session lifetime |
| Weakness if used alone | Session can live forever with continuous requests | Users may be logged out while actively working |
| Common usage | Combined with absolute timeout | Combined with idle timeout and step-up |

~~~mermaid
timeline
    title Example of idle timeout and absolute timeout
    09:00 : Log in, create session
    09:10 : Valid activity, update idle timer
    09:25 : Inactivity
    09:40 : 15-minute idle timeout threshold reached, session expires
~~~

In the example, the session expires at 09:40 even though the 8-hour absolute timeout has not been reached. If the user continues valid activity, the idle deadline shifts while the absolute deadline stays fixed.

## 4. Sliding Expiration vs. Fixed Expiration

Two common ways to manage lifetimes:

**Fixed expiration** sets a fixed deadline. Requests do not automatically extend the deadline. This is typically applied to absolute timeout.

**Sliding expiration** shifts the deadline forward upon accepted activity. It is commonly used for idle timeout: each valid activity updates the activity timestamp or new expiration timestamp.

Example with a 20-minute sliding idle timeout:

| Time | Activity | Idle deadline after activity |
|---|---|---|
| 09:00 | Log in | 09:20 |
| 09:12 | User opens report | 09:32 |
| 09:25 | User saves changes | 09:45 |
| 09:50 | No activity since 09:25 | Session expired at 09:45 |

Sliding expiration must not extend a session indefinitely when policy requires reauthentication. A standard design uses both:

**Session is valid when:** current time is earlier than the idle deadline, earlier than the absolute deadline, and the session/account status has not been revoked.

## 5. Expiration Decision Formula

A conceptual model:

~~~text
idle_deadline     = last_qualifying_activity_at + idle_timeout
absolute_deadline = authenticated_at + absolute_timeout

session_expired =
    now >= idle_deadline
    OR now >= absolute_deadline

session_usable =
    NOT session_expired
    AND session.revoked_at IS NULL
    AND account.status == ACTIVE
    AND other_session_policy_checks_pass
~~~

Field names and actual calculations depend on the system. What matters is that **deadlines are never decided by the client**. The client can display a countdown timer to improve UX, but the server is the authority deciding whether the session remains valid.

### The Server Is the Authoritative Time Source

Do not trust timestamps sent by a browser or device to determine whether a session is unexpired. Users can change local machine clocks, modify JavaScript, or replay requests. The server must use a synchronized system clock and consistent rules across nodes.

For distributed systems, pay attention to:

- Nodes must have sufficiently synchronized clocks.
- Clearly define acceptable clock skew in token protocols.
- Never use client clocks as the sole source for idle/absolute expiry.
- Avoid updating last activity from a node with excessive clock drift.
- Use UTC timestamps or an explicitly standardized time format to avoid timezone bugs.

## 6. Cookies and Server-Side Session Expiry

With server-side sessions, the cookie usually contains only a random ID. The server stores session details in a database, cache, or session store.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as Application
    participant S as Session store
    B->>A: Request + session cookie
    A->>S: Look up session ID
    S-->>A: Principal, createdAt, lastActivity, expiry, status
    A->>A: Check idle, absolute, revoked, account status
    alt Session valid
        A->>S: Update lastActivity if request is eligible
        A-->>B: Response
    else Session expired/revoked
        A-->>B: 401 or login redirect
    end
~~~

### Cookie Attributes

Session cookies must be configured appropriately:

- **Secure:** send only over HTTPS.
- **HttpOnly:** JavaScript cannot read the cookie directly.
- **SameSite:** reduces cookie sending in certain cross-site requests, aiding CSRF defense.
- **Path/Domain:** restrict cookie scope; avoid overly broad domains unless needed.

These attributes protect how cookies are sent and accessed, but do not replace server-side session expiry checks. HttpOnly does not stop XSS from making requests under the user's session; SameSite does not solve every CSRF case.

### Cookie Max-Age/Expires Is Not the Sole Authority

A cookie can have `Max-Age` or `Expires` so the browser knows when to remove it. However:

- Cookie expiration in the browser does not automatically delete session state on the server.
- A client can replay a previously saved cookie using HTTP tools.
- An unexpired cookie in the browser does not mean the server must accept the session.
- Server-side sessions must check expiry/revocation on every request or via a bounded cache.

Therefore, **server-side expiry is mandatory**. Cookie expiration attributes only help synchronize client-side UX.

## 7. Token Expiry Is Not Identical to Session Expiry

A system may use session cookies, access tokens, and refresh tokens simultaneously. Each type has a different lifetime and purpose.

| Component | Meaning of Expiry | What Must Be Checked |
|---|---|---|
| Server-side session | Session state is no longer accepted | Idle, absolute, revoked, account status |
| Session cookie | Browser stops sending cookie per lifetime | Server must still validate the session |
| Access token | Token is rejected after `exp` | Signature, issuer, audience, `exp`, scope, and state if needed |
| Refresh token | Cannot be used to obtain new tokens after expiry/revocation | Client, token family, rotation, and reuse |
| ID token | Expires for client authentication purposes per OIDC | Issuer, audience, nonce, `exp`, and OIDC rules |

Access token expiration does not necessarily end the user's entire session if a valid refresh token exists. Conversely, the server can revoke a refresh token or session while a self-contained access token remains valid until `exp` unless resource servers perform supplemental state checks.

Thus, clearly define:

- Where is the root session created and terminated?
- How long is the access token's lifetime?
- How are refresh tokens issued and rotated?
- How do logout or account suspension affect each token type?
- Do APIs check revocation immediately, or what maximum lag is acceptable?

## 8. Sliding Refresh and Refresh Token Rotation

Refresh tokens generally live longer than access tokens so users do not have to re-login constantly. This creates a high-value asset requiring expiration and rotation/revocation mechanisms.

### Refresh Token Rotation

When the client uses the current refresh token, the authorization server issues a new refresh token and invalidates the old token per policy. If the old token reappears after rotation, it may indicate duplication or replay.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    C->>AS: Refresh token R1
    AS->>AS: Check R1 active, valid client, and unexpired
    AS->>AS: Revoke R1, issue R2 and new access token
    AS-->>C: New access token + R2
    Note over C,AS: If R1 is reused, detect reuse and handle token family per policy
~~~

Rotation does not mean refresh tokens can be extended endlessly. There should be an absolute lifetime cap for the grant/token family and reauthentication conditions. If every refresh sets a new absolute expiry with no ceiling, a stolen token could maintain access indefinitely.

### Race Conditions During Refresh

An application might send two nearly simultaneous refresh requests—for example, multiple API calls receiving 401 at once. If the first request rotates R1 to R2, the second request still sends R1 and is treated as reuse. Clients should synchronize refreshes so only one refresh operation runs per token family and handle retries safely.

The authorization server must also define behavior on reuse detection to avoid falsely locking out legitimate retried requests without opening a wide replay window.

## 9. Re-Authentication and Step-Up

Session expiration is not the only way to ask users to prove identity again. The system may require **reauthentication** when:

- Too much time has passed since the last authentication.
- The user changes password, recovery email, or MFA methods.
- The user adds a new passkey or trusted device.
- Performing sensitive actions like granting admin roles, exporting data, or changing payout accounts.
- Risk signals appear, such as a new device, unusual location, or token reuse.

**Step-up authentication** requires a stronger method or higher assurance level for a specific action. For instance, an ordinary session allows viewing reports; before exporting all data, the system requires a passkey with user verification.

Reauthentication must not rely solely on a client-sent timestamp. The server needs to know the completed authentication time and method, bound to the session and a trusted issuer.

### Auth Time and Freshness

In federated protocols, claims or fields such as `auth_time` can indicate the most recent authentication. Resource servers or RPs must interpret this claim per protocol and check freshness according to policy. Never infer from a freshly refreshed token that the user just reauthenticated with MFA.

## 10. Logout, Expiry, and Revocation

Three related but distinct actions:

- **Logout:** user proactively ends the session or the application performs sign-out.
- **Expiry:** session automatically becomes invalid when time conditions are met.
- **Revocation:** system proactively invalidates a session/credential/token before expiration due to an event or policy decision.

Logging out on one client does not automatically revoke all sessions on other devices unless the system provides that capability. Logging out of an application also does not necessarily log out of the IdP or other SSO applications.

### When Should Revocation Occur?

- User reports a lost device or compromised cookie.
- Token reuse, anomalous login, or phishing is detected.
- Password/MFA/passkey is changed due to suspected takeover.
- Account is suspended, disabled, or an employee leaves.
- Administrator proactively terminates sessions.
- Permissions or account status change such that old sessions are no longer appropriate.

### Server-Side Logout

With a session store, logout should mark the session revoked or delete session state. Deleting the cookie only in the browser is insufficient if the cookie was copied earlier.

With self-contained JWTs, removing the token from the client does not revoke stolen copies. Short access token lifetimes, refresh token revocation, a denylist/`jti`, token versioning, or session/account status checks are needed depending on requirements.

## 11. Distributed Systems and Session Caching

In multi-instance systems, sessions may be stored in Redis, a database, or a centralized session service. Every node handling requests must observe session state with appropriate consistency.

### Common Mistakes

1. Node A revokes a session, yet node B continues using an old active cache entry.
2. One node updates last activity, while another overwrites it with an older timestamp.
3. Cache TTL is longer than the idle/absolute timeout.
4. Replication lag allows revoked sessions to remain accepted.
5. Clock skew between nodes causes sessions to expire early or late.
6. Concurrent requests update a session after it has already been revoked.

### Consistency Policies

| Data | Design Requirement |
|---|---|
| Revocation status | Needs rapid propagation; caches must be bounded and invalidated |
| Absolute expiry | Fixed deadline, never overwritten by last activity |
| Last activity | Atomic/monotonic updates or avoid writing older timestamps |
| Account status | Synchronized fast enough for the risk level |
| Token family state | Rotation/reuse requires atomic operations |

Do not let cache TTL serve as the sole mechanism determining session expiry if TTL can drift from policy. Store deadlines inside the record and re-check timestamps on every access.

## 12. Race Conditions Around Expiration Time

Suppose a session expires at 10:00. One request begins at 09:59:59 and another begins at 10:00:01. The server needs clear rules:

- Requests starting after the deadline must be rejected.
- In-flight requests when the deadline arrives may complete or be aborted per policy; avoid issuing new privileges/sessions from an expired state.
- Updating last activity must check that the session is unexpired and unrevoked within the same transaction or atomic operation.
- Never allow an old request to overwrite a `revoked` status back to `active`.

### Session Validation Pseudocode

~~~typescript
async function validateSession(sessionId, now) {
  const session = await sessionStore.get(sessionId);
  if (!session) return { valid: false, reason: "not_found" };

  if (session.revokedAt) {
    return { valid: false, reason: "revoked" };
  }
  if (now >= session.absoluteExpiresAt) {
    return { valid: false, reason: "absolute_expired" };
  }
  if (now >= session.lastActivityAt + IDLE_TIMEOUT_MS) {
    return { valid: false, reason: "idle_expired" };
  }

  const account = await accountStore.get(session.accountId);
  if (!account || account.status !== "ACTIVE") {
    return { valid: false, reason: "account_inactive" };
  }

  return { valid: true, session, account };
}
~~~

This is pseudocode describing conditions. In real implementations, updating activity must re-check status atomically to avoid races with logout/revocation. Do not take `now` from the client and do not rely solely on cache TTL.

### Conditional Renewal

An idle activity update can use an equivalent condition:

~~~sql
UPDATE sessions
SET last_activity_at = :server_now
WHERE session_id = :session_id
  AND revoked_at IS NULL
  AND absolute_expires_at > :server_now
  AND last_activity_at + :idle_timeout > :server_now;
~~~

If zero rows are updated, the request must not resurrect an expired session. Exact syntax and interval arithmetic depend on the database engine; this example only illustrates the conditional update principle.

## 13. Choosing Timeouts Based on Risk

No single timeout number fits every application. Balance sensitivity, device, environment, UX, and reauthentication friction.

| Application Type | Reference Idle Timeout | Reference Absolute Timeout | Notes |
|---|---:|---:|---|
| Low-sensitivity content | 30–60 minutes | 12–24 hours | Evaluate shared-device usage |
| Internal business portal | 15–30 minutes | 8–12 hours | Depends on organization policy and devices |
| HR / financial data | 5–15 minutes | 4–8 hours | Step-up for data exports / critical changes |
| Administration console | 5–15 minutes | 1–8 hours | Prefer phishing-resistant auth, monitoring, and re-auth |
| Shared devices / kiosks | Very short or end upon leaving task | Per shift or task | Explicit logout, wipe local data |

These ranges are starting examples for discussion, **not mandatory standards**. Cross-reference standards, industry regulations, your threat model, and organizational UX research. Never apply a table value mechanically.

### Influencing Factors

- Value and sensitivity of data.
- Likelihood of device theft and screen-lock enforcement.
- Whether users work on personal or shared devices.
- Presence of MFA/passkeys and recency of authentication.
- Whether the session holds admin privileges or performs transactions.
- Ability to revoke sessions/tokens rapidly across all services.
- Operational requirements such as long jobs, uploads/downloads, or prolonged tasks.

## 14. Long Sessions and Background Tasks

Some tasks exceed the idle timeout: uploading large files, processing reports, editing documents, or running jobs. Sessions should not be extended merely because a background process sends heartbeats.

Design options:

- Decouple background tasks from the interactive session; jobs run under a service identity or separate narrow-scoped token.
- Allow completing a request already authorized before the deadline per policy, without granting new authorizations after session expiry.
- Require the user to reauthenticate before resuming sensitive operations.
- Use draft-saving mechanisms and restore work after re-login.
- Warn before expiration so users can save changes, while the server still enforces the deadline.

Never let hidden polling requests or unbounded WebSocket heartbeats keep a user session alive after the user leaves the device. Clearly define which signals count as interactive activity.

## 15. Practical Scenario: Abandoned Admin Session

**Context:** An administrator logs into a dashboard using a passkey. The session cookie has a 30-minute idle timeout, but no absolute timeout. The frontend sends notification-polling requests every minute, and middleware updates `last activity` on every request.

### Risk Analysis

1. The admin leaves the computer while the browser stays open.
2. Polling requests continue sending the cookie every minute.
3. The server updates `last activity` on every automated request.
4. The idle timeout is never reached.
5. If the cookie is stolen, the session can survive for a very long time.

### Remediation

- Add an absolute timeout to cap total session lifetime.
- Exclude polling/telemetry from counting as user activity.
- Optionally require presence confirmation or re-auth before privileged actions.
- When the user logs out or the account is revoked, mark the session revoked server-side.
- Ensure caches/session stores across all nodes receive revocation status rapidly enough.
- Test that old cookies are rejected past the deadline, even if the client keeps sending requests.

### Decision Table

| Event | Idle deadline | Absolute deadline | Outcome |
|---|---|---|---|
| Log in 09:00 | 09:30 | 17:00 | Session active |
| User interacts 09:10 | 09:40 | 17:00 | Session continues |
| Polling 09:20 | Unchanged if not qualifying activity | 17:00 | Does not extend session |
| User interacts 09:35 | 10:05 | 17:00 | Session continues since action was before idle deadline |
| User interacts 10:06 | 10:05 passed | 17:00 | Must log in again |
| New session after re-auth 10:10 | 10:40 | 18:10 | New deadlines per policy |

The timestamps only illustrate a 30-minute idle timeout and an 8-hour absolute timeout. Systems may handle requests started before the deadline differently, provided it is defined consistently.

## 16. Testing Session Expiry

Tests should cover time, state, devices, and multiple nodes:

| Case | Expected Result |
|---|---|
| No activity until idle deadline | Subsequent request is rejected |
| Valid activity before idle deadline | Idle deadline is extended per policy |
| Continuous polling/telemetry | Does not extend idle if excluded from activity |
| User continuously active past absolute deadline | Session still expires |
| Cookie has valid Max-Age, server session expired | Server rejects |
| Cookie deleted in browser, server session still active | Browser stops sending ID; server still needs TTL/cleanup or revocation for the session record |
| Session revoked on node A | Node B stops accepting it within consistency bounds |
| Request concurrent with logout | Must not reactivate revoked session |
| Rotated refresh token reused | Reuse detected and token family handled |
| Account suspended before expiry | Session rejected per account status |
| Client clock altered | Does not alter server-side expiry decisions |
| Request past deadline from custom client | Server still rejects |
| Privileged session performs sensitive action | Requires freshness/step-up if policy specifies |

### Clocks in Testing

You do not need to wait many real minutes in every test. Use a clock abstraction or fake clock in unit/integration tests to check before, at, and after deadlines. Add integration tests for caches, databases, and multiple nodes because a fake clock alone does not uncover replication lag or race conditions.

## 17. Session Expiry Design Checklist

- [ ] Distinguish idle timeout, absolute timeout, token expiry, and revocation.
- [ ] Deadlines are calculated and verified on the server, never trusting client clocks.
- [ ] Idle activity updates only on policy-accepted activity.
- [ ] Absolute timeout prevents sliding expiration from extending sessions forever.
- [ ] Cookies have appropriate Secure, HttpOnly, SameSite, and domain/path scope.
- [ ] Server checks expiry even when the browser-side cookie has not expired.
- [ ] Refresh tokens have appropriate expiry, rotation, reuse detection, and revocation.
- [ ] Logout and account suspension handle sessions/tokens across all related services.
- [ ] Re-auth/step-up is required for sensitive operations and overly old sessions.
- [ ] Caches and distributed nodes synchronize expiry/revocation state within required bounds.
- [ ] Updating last activity cannot overwrite revoked status or resurrect expired sessions.
- [ ] Policies exist for long requests, WebSockets, polling, and background tasks.
- [ ] Logs suffice for investigation without recording usable cookies/session IDs/tokens.
- [ ] Tests cover idle, absolute, logout, refresh reuse, clock skew, and race conditions.

## Key Takeaways

Session expiry limits how long an authenticated state remains accepted. **Idle timeout** ends a session after a period without valid activity; **absolute timeout** limits total duration since authentication. Combining both terminates abandoned sessions while preventing sliding expiration from extending indefinitely.

Browser cookie expiry does not replace server checks. Access tokens, refresh tokens, and sessions have distinct lifecycles; logout, expiry, and revocation are also distinct actions. Validate deadlines server-side, handle state consistently across distributed systems, revoke on risk, and require reauthentication before sensitive actions.
