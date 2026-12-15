# Idle Timeout in Session Management: Controlling Inactive Sessions in the IAM Identity Lifecycle

A Finance employee logs in to the reporting portal via **Single Sign-On (SSO)** at 09:00, reads reports for a few minutes, and steps away from the computer without locking the screen. At 10:30, someone else reopens the browser tab and attempts to export data. In a properly configured system, **an application session inactive for long enough must expire on the server side**, regardless of whether the UI still shows the old page or the cookie still sits in the browser. However, if the browser calls a notification refresh API every 30 seconds and every request is counted as "activity," the session may **never expire on its own**.

Another issue arises when an employee becomes a **Mover** or **Leaver**: permissions have changed in IAM, yet tokens, application sessions, or PAM sessions remain usable. A system may enforce a 15-minute idle timeout and still leave **residual access** if it merely waits for natural session expiration instead of revoking on lifecycle events.

**Idle timeout (inactivity timeout)** is the mechanism that bounds how long an **interactive access session** stays valid starting from the **last activity accepted by the system as meaningful**. Once inactivity reaches the policy threshold, the system must **reject continued use of the session**, while deciding whether re-login, reauthentication, or step-up is required.

This lesson belongs to the **Session management** chapter of the **Identity Lifecycle** module in **Identity and Access Management (IAM)**. It ties idle timeout to **Joiner–Mover–Leaver** identity lifecycle management, IdP/SSO, SCIM, RBAC/ABAC, service accounts, PAM/PIM, auditing, and the goal of reducing **residual access**.

> **Key Principle:** Idle timeout must be **enforced by the authority validating/authorizing the session**, not merely by a JavaScript counter or hiding the page. An expired session must never be revived by late requests, background polling, token refreshes, or stale JML events.

## 1. What Is Idle Timeout?

A **session** is generally a collection of state associating distinct requests with an **authenticated principal** and an **access context**. For web applications, a session may be identified by a cookie holding an **opaque session ID**; in other architectures, the system may use tokens or a combination of tokens and server-side state.

**Idle timeout** bounds the **inactivity interval** between events eligible to extend session validity. For example:

- Policy: `idleTimeout = 15 minutes`.
- Last valid activity: 09:10.
- No qualifying activity through 09:25.
- At expiration per boundary rules, the session is no longer accepted.

Yet a critical question arises: **what qualifies as "activity"?** A user button click, an application API request, a WebSocket heartbeat, or automatic OAuth token refresh? Without defining this, an idle timeout policy may fail to achieve its intent.

### 1.1. Security Objectives

- Reduce the window during which an **unattended machine** still grants access.
- Narrow the usability window of stolen session cookies/tokens in revocable or bounded-lifetime models.
- Limit active admin sessions after a user stops working.
- Force policy-driven reauthentication when fresh assurance is needed.
- Coordinate with JML so permissions do not persist indefinitely via old sessions.
- Provide audit evidence: when the session started, when it was extended, and why it ended.

### 1.2. What Idle Timeout Does Not Guarantee

Idle timeout **does not by itself**:

- Revoke issued bearer access tokens if resource servers still trust them.
- Log out of IdP SSO across all applications.
- Stop an attacker continuously sending qualifying requests.
- Detect that a user walked away just because a page remains open.
- Replace screen locks, device controls, or MFA.
- Remove entitlements after Mover/Leaver if targets receive no events.
- Close all WebSocket/TCP connections unless enforced by the server.
- Prove an action was performed by a live human when clients can be automated.

Therefore, idle timeout is **one defense layer**, working alongside absolute lifetimes, revocation, reauthentication, device posture, and authorization.

## 2. Distinguishing Lifetime Types

Many settings use the word "timeout" with very different meanings.

| Concept | When Does the Clock Start? | Upon Expiration |
|---|---|---|
| **Idle timeout / inactivity timeout** | Most recent meaningful session activity. | Session rejected due to prolonged inactivity. |
| **Absolute session lifetime** | Session creation / login per policy. | Session expires despite continuous activity. |
| **Authentication freshness** | Actual user authentication with IdP/app. | Requires reauthentication or step-up for freshness-sensitive operations. |
| **Access token expiration** | Token `exp` or issuer-defined time. | Resource server rejects the expired token. |
| **Refresh token inactivity/expiry** | Per issuer/token family policy. | Can no longer exchange for new tokens. |
| **Cookie Max-Age/Expires** | Handled by the browser for the cookie. | Browser may stop sending the cookie. |
| **Remember-me lifetime** | When the remember-me mechanism was established. | Can no longer auto-reestablish authentication via that mechanism. |
| **PAM/JIT activation TTL** | When privilege elevation was activated. | Elevated privilege must cease per policy. |
| **WebSocket idle/heartbeat timeout** | Protocol/connection activity. | Connection may drop without necessarily expiring the app session. |
| **Screen lock / device inactivity** | Input activity on the device. | Locks the device; does not automatically revoke backend sessions. |
| **API request timeout** | Start of a specific request. | Request aborts/times out; not a logout. |

### 2.1. Example of Multiple Clocks Coexisting

```text
09:00  User authenticates at IdP.
09:01  Application creates local session.
09:05  User opens report (meaningful activity).

Local session idle timeout:      15 minutes
Local session absolute lifetime:  8 hours
IdP SSO session lifetime:        per IdP policy
Access token lifetime:           5 minutes
PAM privileged activation:       30 minutes
```

If there is no activity after 09:05, the local session can expire at 09:20. **The IdP still has an SSO session** and may re-establish a new local session if the application redirects to re-login. If security policy requires the user to **present a fresh authentication factor**, appropriate reauthentication rules are needed rather than simply dropping the local session.

### 2.2. Do Not Turn Idle Timeout Into "Sliding Forever"

If every request extends the idle deadline by 15 minutes, a user or script can keep the session alive indefinitely. **Absolute lifetime** is an independent ceiling ensuring the session must terminate or require re-auth after a maximum duration despite constant activity.

Example:

```text
sessionCreatedAt = 09:00
absoluteExpiresAt = 17:00

lastMeaningfulActivityAt = 16:55
idleTimeout = 15 minutes

effectiveExpiresAt = min(17:10, 17:00) = 17:00
```

### 2.3. Align Policies with Risk

A session viewing internal announcements may have a different timeout than one administering vaults, payments, or production. Numbers in this lesson **are illustrative only**, not standard SLAs or claims of universal mandates.

## 3. Exact Time Model

Definitions:

- \(t_0\): valid session creation time.
- \(t_a\): timestamp of the **last meaningful activity** accepted by the backend.
- \(T_i\): idle timeout duration.
- \(T_{\mathrm{abs}}\): absolute lifetime.
- \(t_{\mathrm{revoked}}\): early revocation time due to logout, security, or JML, if any.
- \(t\): timestamp when the server evaluates the request.

A common formula:

\[
t_{\mathrm{idle-expire}} = t_a + T_i
\]

\[
t_{\mathrm{effective-expire}} = \min(t_a + T_i,\; t_0 + T_{\mathrm{abs}})
\]

A session remains valid only if it has not been revoked, identity/policy conditions still pass, and:

\[
t < t_{\mathrm{effective-expire}}
\]

In this example, **at the exact expiration instant** (`t == expiresAt`), the session is **no longer valid**. Organizations must pick and consistently test boundary comparisons; never let frontend and backend follow different rules.

### 3.1. Illustrative Timeline Table

Suppose a session starts at 09:00, idle timeout 15 minutes, absolute lifetime 8 hours:

| Time | Event | `lastMeaningfulActivityAt` | Idle Deadline |
|---|---|---|---|
| 09:00 | Log in, session created. | 09:00 | 09:15 |
| 09:08 | User views invoice details. | 09:08 | 09:23 |
| 09:10 | Automatic notification poll. | 09:08 | 09:23 |
| 09:17 | User performs search. | 09:17 | 09:32 |
| 09:25 | Silent token refresh. | 09:17 | 09:32 |
| 09:32 | No new activity. | 09:17 | **EXPIRED** |
| 09:33 | Old tab calls export API. | 09:17 | **DENY** |

If the app counts polls/refreshes as activity, the deadline keeps shifting and the design fails its policy.

### 3.2. Time Must Be Verified Server-Side

- Server uses a trusted clock synchronized appropriately.
- Browser countdowns are for **display**, not authoritative decisions.
- Session state in storage can use UTC timestamps or equivalent instants.
- If multiple nodes have clock skew, policy must bound drift and ensure consistent calculation.
- When using Redis/cache TTLs, TTL must align with both idle and absolute rules; never let cache auto-extend past the ceiling.
- `lastActivityAt` must never be taken directly from the client clock as verified truth.

## 4. What Counts as "User Activity"?

This is the single most important design decision for idle timeout.

### 4.1. Meaningful Activity Typically Includes

- User intentionally opening an authenticated page or resource.
- User searching, navigating inside the app, or editing a record.
- User submitting a form or approving a valid decision.
- User performing an authorized business action.
- A UI interaction accepted by policy as proof the user is using the session, with appropriate anti-abuse controls.

### 4.2. Requests That Should Not Auto-Extend

- Scheduled notification/metrics polling.
- WebSocket heartbeats or transport ping/pongs.
- Unbounded auto-save running without new interaction.
- Background OAuth access token refreshes.
- Health checks, monitoring probes, or prefetches.
- Service worker syncs, push notifications, or telemetry.
- Another page issuing background requests after the user stepped away.
- Requests already rejected due to session expiration.
- Requests unrelated to the current subject or unauthenticated.

A blanket rule like `everyAuthenticatedRequestExtendsSession=true` easily defeats idle timeout in modern SPAs.

### 4.3. Should Mouse Movement and Keyboard Events Be Used?

UI events can be used to **update countdown displays**, trigger warnings, or send bounded signals. However:

- JavaScript events can be synthesized by automation.
- Input events do not guarantee a genuine human user.
- Covered or background tabs may still emit events.
- XSS or a compromised client can spoof interactions.
- Client events do not by themselves prove the session remains valid.

For sensitive privileges, the backend should prioritize **authenticated business actions or reauthentication**; if a UI "keep-alive" endpoint exists, it must enforce policy, authorization, rate limits, and strict bounds.

### 4.4. Debate: Is a User Reading a Long Document "Idle"?

Someone might read a document for 20 minutes without touching the keyboard. Under interaction-based definitions, the session may expire even while **the person is still working**. This is a trade-off between security and UX:

- Display a warning before expiration.
- Allow users to extend via an intentional action if policy permits.
- Save unsubmitted work locally in a safe way, without storing secrets or uncontrolled sensitive data.
- For high-risk roles, accept reauthentication upon return.
- Never inflate timeouts indefinitely just because a page is open.

## 5. Idle Timeout and Distinct Session Layers

An SSO journey often involves multiple **independent** sessions:

1. **IdP session:** login state at the identity provider.
2. **Service Provider / Relying Party session:** application session after SAML/OIDC.
3. **OAuth token session:** access/refresh tokens issued by the Authorization Server.
4. **Browser cookie state:** how the browser stores and transmits cookies.
5. **API gateway session/context:** if the gateway maintains policy/session state.
6. **PAM broker session/JIT activation:** separate privileged state.
7. **Resource/application session:** state at the target application.
8. **Device/network session:** VPN, NAC, Wi-Fi, or desktop lock.

### 5.1. Multi-Layer Diagram

```mermaid
flowchart LR
    USER["Human / Browser"] --> APP["Application session"]
    USER --> IDP["IdP SSO session"]
    APP --> TOKEN["OAuth access/refresh token state"]
    APP --> GW["API gateway / PEP"]
    GW --> API["Business API/resource"]
    USER --> PAM["PAM session / JIT role"]
    PAM --> TARGET["Privileged target"]
    HR["HRIS/JML"] --> IAM["IAM / Policy"]
    IAM --> IDP
    IAM --> APP
    IAM --> PAM
    IAM --> TARGET
```

Arrows into IdP/targets represent logical governance relationships, **not an implication that every application receives JML events synchronously**. That is precisely why revocation and reconciliation mechanisms are needed.

### 5.2. Local Session Expiry Does Not Delete the IdP Session

An application hitting a 15-minute idle timeout might:

- Delete the local session.
- Redirect the user to the OIDC Authorization Endpoint.
- The IdP still holds an SSO session.
- The IdP returns an authorization result without prompting for a password.
- The application creates a new local session.

If the security requirement is **genuine reauthentication after 15 minutes of idle time**, that behavior may fall short. The app needs **fresh authentication** rules aligned with the IdP and must verify `auth_time`/authentication context where supported by the protocol and provider.

### 5.3. IdP Session Expiry Does Not Automatically End App Sessions

Conversely, IdP logout or IdP idle timeout may not proactively terminate existing application sessions without logout/session-revocation integration. Applications need **their own session policies and logout event listeners** where supported.

## 6. Sliding Expiration and Absolute Expiration

### 6.1. Sliding Idle Expiration

When valid activity occurs, the server updates the last activity time and pushes the idle deadline forward:

```text
createdAt = 09:00
idleTimeout = 15m
absoluteExpiresAt = 17:00

09:00 -> idleExpiresAt 09:15
09:12 meaningful action -> idleExpiresAt 09:27
09:20 meaningful action -> idleExpiresAt 09:35
09:31 meaningful action -> idleExpiresAt 09:46
...
16:55 meaningful action -> idleExpiresAt 17:00 (absolute cap)
```

### 6.2. Fixed Timeouts Independent of Activity

A policy may skip extending sessions on activity and use a fixed lifetime instead. That is **absolute/fixed expiration**, not traditional idle timeout. High-risk systems often enforce both sliding idle and fixed absolute caps.

### 6.3. Refresh Must Not Create an "Immortal" Session

A common implementation bug:

```text
every API request:
    session.lastActivity = now
    session.expiresAt = now + 15 minutes
```

If a background job keeps polling APIs, the session never goes idle. Another bug is login refresh / remember-me **creating a brand-new session after every expiry without enforcing policy checks**. Define **user presence/meaningful activity** clearly and enforce absolute/session-family caps.

### 6.4. Preventing Session Resurrection

After logout or security revocation, an in-flight slow request must not update `lastActivityAt` and flip the session back to ACTIVE.

Example:

```text
Request A: starts at 09:14:59
Request B: Logout finishes at 09:15:00
Request A: finishes at 09:15:01, tries to update lastActivity
```

If session state is overwritten without transaction/version guards, Request A can "resurrect" the session. Use conditional updates: **session ACTIVE, unexpired, unrevoked, matching version**.

## 7. Architecture for Enforcing Idle Timeout

### 7.1. Responsible Components

- **Authentication component:** authenticates users, creates sessions and session identifiers.
- **Session registry/store:** persists `createdAt`, `lastActivityAt`, expiry, status, and security context.
- **Session enforcement middleware/PEP:** checks time bounds before passing requests to resources.
- **Activity classifier:** decides which requests/events qualify for renewal.
- **Policy engine:** selects limits by risk, role, resource, or session assurance.
- **IdP/SSO integration:** creates/destroys local sessions and handles reauthentication.
- **Token service:** issues/revokes tokens per policy.
- **IAM/JML event consumer:** processes Mover/Leaver/revocation events.
- **PAM/PIM:** manages privileged sessions and entitlements separately.
- **Audit/SIEM:** logs expirations, logouts, revocations, retries, and mismatches.
- **Reconciliation:** verifies permissions are truly gone when needed.

### 7.2. Request Check Ordering

A secure backend flow:

1. Extract session reference from protected cookie/token.
2. Verify session identifier and authentication binding.
3. Read session state from an authoritative source.
4. Check **REVOKED**, invalidated, or lifecycle policy first.
5. Check absolute expiry.
6. Check idle expiry **before updating activity**.
7. Check role/ABAC/resource authorization for the action.
8. Determine whether the request is meaningful activity eligible for update.
9. Perform a conditional atomic activity update.
10. Execute the action or return an appropriate DENY/reauth response.
11. Log audit events at the required detail level.

If the system updates activity before checking expiry, a slightly overdue request can resurrect the session.

### 7.3. Sequence Diagram

```mermaid
sequenceDiagram
    participant B as Browser / Client
    participant S as Session Middleware
    participant DB as Session Store
    participant P as Policy / Authorization
    participant A as Application API
    participant AUD as Audit

    B->>S: Authenticated request + session identifier
    S->>DB: Read authoritative session state
    DB-->>S: createdAt, lastActivityAt, status, version
    S->>S: Check revoked, absolute and idle expiry
    alt Expired / revoked
        S->>DB: Atomically invalidate if needed
        S->>AUD: SESSION_EXPIRED / ACCESS_DENIED
        S-->>B: 401 or login redirect according to endpoint
    else Active
        S->>P: Evaluate principal, device, action, resource
        P-->>S: ALLOW / DENY
        opt Meaningful authenticated activity eligible for renewal
            S->>DB: Conditional touch (ACTIVE + version + time bounds)
        end
        S->>A: Continue authorized request
        A-->>B: Result
    end
```

Middleware should not renew sessions **by default** when the API returns DENY or policy rejects the request; renewal eligibility must be designed and tested per context.

## 8. Session Cookies in Browsers

### 8.1. Cookies Should Carry an Opaque Session ID

An illustrative header example:

```http
Set-Cookie: __Host-session=OPAQUE_RANDOM_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

Where:

- `Secure`: cookie sent only over connections the browser deems secure (typically HTTPS).
- `HttpOnly`: page JavaScript cannot read the cookie; does not prevent XSS from making cookie-bearing requests.
- `SameSite`: restricts certain cross-site cookie transmissions; does not replace full CSRF defense.
- `__Host-` prefix: applies browser-enforced cookie constraints, including no `Domain`, `Path=/`, and `Secure`.
- The cookie value must have high entropy, be unpredictable, and contain no plaintext sensitive info.
- Cookies carry `Max-Age` or `Expires` when strategy calls for it; session cookies may be used, yet the server still enforces expiration.

**Do not default to `localStorage` for bearer tokens if a cookie/Backend-for-Frontend model fits**, since JS-accessible tokens are exposed to XSS. Choose storage based on the threat model and application.

### 8.2. Cookie Expiry Differs from Server Idle Timeout

Suppose a cookie stays valid in the browser for a day while server idle timeout is 15 minutes. After 15 minutes, the browser still sends the cookie—**the server must reject it**. If the server relies solely on the browser dropping expired cookies, an attacker or modified client can keep sending the old value.

Conversely, cookies may be cleared before server expiry; the user must then start a new session. Policy must never assume both clocks stay synchronized.

### 8.3. Session Fixation and Session Rotation

Right after login or elevating assurance/privileges, the system should **regenerate the session identifier** per policy to mitigate session fixation. Idle timeout does not replace this.

A leaked session ID should be revoked; shortening idle duration alone does not stop an attacker who remains active. Support session revocation and concurrent session controls where appropriate.

### 8.4. CSRF

Because browsers attach cookies automatically, state-changing endpoints such as `/logout`, `/session/extend`, or business mutations need appropriate **CSRF controls** (tokens, origin checks, `SameSite`, and defense-in-depth). Never let a third-party website extend a session or trigger actions via unchecked cross-site requests.

## 9. Pre-Timeout Warning UI

### 9.1. Good UX Patterns

An application can:

- Display a countdown based on the **server-published deadline**.
- Warn a configurable interval before expiration (e.g., 60 seconds).
- Clearly state "Your session will expire unless you continue."
- Allow **Continue session** via deliberate action if policy permits.
- Save drafts safely or warn of unsaved work.
- When the server returns expired, purge sensitive UI state per policy and redirect to login.
- Avoid exposing cached documents to a new unauthenticated user.

### 9.2. The Frontend Must Not Hold Decision Authority

A JavaScript snippet like:

```javascript
let secondsRemaining = 900;
setInterval(() => {
  secondsRemaining--;
  if (secondsRemaining === 0) {
    showLoginScreen();
  }
}, 1000);
```

**Is not an adequate security control.** Browsers sleep, tabs get throttled, clocks can be altered, users can disable scripts, or attackers can call APIs directly. Server-side enforcement is mandatory.

### 9.3. Warnings and Extensions Must Be Safe

If an app offers a session-extension button:

1. User genuinely clicks intentionally.
2. Endpoint checks an ACTIVE, unexpired session.
3. CSRF/authorization/rate limits are enforced.
4. Backend enforces idle/absolute expiry.
5. If policy demands, trigger reauthentication or step-up.
6. Server returns the newly accepted expiry timestamp.
7. UI updates its countdown from the server response.

Never let the client send `extendUntil=2099-01-01` to dictate lifetime.

### 9.4. Users Filling Long Forms

A user may be composing a large form without submitting yet. Options:

- Auto-save drafts to an **authorized channel** without unconditionally counting auto-save as session renewal.
- Warn of expiration before data is lost.
- Temporarily persist locally per sensitive-data policy.
- When submitting after expiry, require reauthentication then safely restore the draft.
- Never auto-submit sensitive data on an expired session merely because the UI remained open.

## 10. SPAs and Background Requests

**Single-Page Applications (SPAs)** routinely fire background API calls without user interaction: notification polling, telemetry, preloads, permission refreshes, and silent token renewals.

### 10.1. Common Mistake

```text
SPA polls notifications every 30 seconds
  -> GET /notifications
  -> session.lastActivityAt = now
  -> 15-minute idle timeout keeps sliding
  -> session lives indefinitely while browser stays open
```

This is an **activity-definition bug**, not a 15-minute config bug.

### 10.2. Activity Classification

An illustrative policy:

| Request | Extends Idle? | Notes |
|---|---|---|
| User opens invoice via intentional click. | Yes, if authenticated and policy permits. | Backend should not rely solely on client flags. |
| User submits form. | Yes if request is valid and session active. | Authorization remains independent. |
| User clicks "Continue session." | May do so. | CSRF, rate limit, absolute cap. |
| Automatic notification polling. | No. | Does not prove presence. |
| Health/metrics. | No. | Unrelated to user activity. |
| Automatic OAuth refresh. | Not by default. | Token lifecycle differs from app idle. |
| WebSocket ping/pong. | No. | Transport heartbeat. |
| Background prefetch. | No. | No user interaction. |
| Request receiving 401 for expired session. | No. | Never resurrect session. |
| Policy-DENIED API call. | Policy-dependent, usually no. | Stops attackers from keeping sessions alive via unauthorized calls. |

### 10.3. Do Not Rely Solely on Endpoint Names

`GET /reports` might be triggered by a user click **or a prefetch**. The backend may need controlled action/flow differentiation combining request semantics with bound activity tokens/channels. No HTTP method alone proves human presence; for high-risk actions, **fresh authentication and action-level authorization** matter more than client-asserted activity flags.

## 11. WebSockets, SSE, and Long-Lived Connections

### 11.1. Transport Heartbeats Are Not User Activity

WebSockets frequently send pings/pongs or application heartbeats to keep connections alive. If heartbeats extend the authenticated session indefinitely, idle policies can be bypassed.

Distinguish:

- **Connection idle timeout:** network/gateway drops quiet connections.
- **Application session idle timeout:** user performs no qualifying activity.
- **Access token lifetime:** credential may expire while the socket stays open.
- **PAM session TTL:** elevated privilege expires independently of heartbeats.

### 11.2. Revalidating Long-Lived Connections

For WebSockets/SSE or streaming APIs, define policy for:

- Authentication at handshake and when revalidation occurs.
- Whether session revocation/JML events close the connection.
- Whether idle/absolute deadlines run via server schedulers or per-message checks.
- Resource permission changes while the socket is open.
- Whether long-running operations may finish post-expiry per risk policy.
- Auditing connection open/close events and reasons.

A WebSocket opened before a user becomes a Leaver **must not continue streaming sensitive data until the socket drops on its own**.

### 11.3. Message Check Example

```text
onWebSocketMessage(connection, message):
    session = loadAuthoritativeSession(connection.sessionId)

    if session.revoked or session.expiredAt <= now:
        closeConnectionWithPolicyCode()
        return

    if !canAccess(session.principal, message.action, message.resource):
        denyMessage()
        return

    if message.isMeaningfulAuthorizedInteraction:
        touchSessionConditionally()
    performAction()
```

This is pseudocode. When an app must cut off **immediately** at expiration even without incoming messages, a **server-side scheduler/timer** or proactive close mechanism is required rather than waiting for the next message.

## 12. IdP/SSO: Application Sessions vs. IdP Sessions

### 12.1. In SAML SSO

A Service Provider (SP) can create a local session after validating a SAML Response/Assertion. The IdP maintains its own SSO session. When SP idle timeout occurs:

- The SP terminates its local session.
- SAML Single Logout (SLO), if configured, has implementation, reachability, and coverage constraints.
- The IdP session may persist; that neither proves the SP session was revoked nor vice versa.
- When the user returns, the IdP may perform SSO without prompting for a password again.

**Do not assume SP idle timeout closes all SAML-federated applications.**

### 12.2. In OIDC

A Relying Party (RP) may:

- Maintain a local web session after OIDC login.
- Use `id_token` to verify identity at login per proper workflow.
- Use access tokens to call APIs/resource servers where appropriate.
- Use refresh tokens per policy to maintain OAuth authorization.
- Enforce idle timeout on its local session independently.

To require recent authentication, use **OIDC `max_age`** or IdP-supported login/step-up flows, then verify `auth_time` and required assurance. `prompt=login` can request reauthentication, though actual behavior depends on the IdP; never assume uniform semantics across issuers without verification.

### 12.3. Silent SSO Session Re-establishment

A UX/security quirk:

```text
10:00  Local session IDLE_EXPIRED.
10:01  Browser redirects to IdP.
10:01  IdP still has SSO session -> returns authorization response.
10:02  App creates new local session without user input.
```

This is **not necessarily a protocol bug**. However, if policy mandates **reauthentication after idle time**, the app must configure/evaluate the IdP requirements accordingly rather than letting local cookies quietly regenerate.

### 12.4. Global Logout Is an Integration Problem

Mechanisms like OIDC back-channel/front-channel logout or SAML SLO vary by product and configuration. Determine:

- Which apps receive logout notifications.
- Whether back-channel events verify signature/issuer/audience and replay.
- App session mapping from IdP subject/session ID.
- If a logout event is lost, what residual window idle/absolute timeouts bound.
- Whether issued tokens are revoked.
- On JML Leaver, whether proactive revocation paths exist outside SSO.

## 13. OAuth Access Tokens, Refresh Tokens, and Idle Timeout

### 13.1. Access Tokens Are Not Application Session Cookies

OAuth access tokens are used by resource servers to authorize actions per claims/scopes and policy. If self-contained JWTs are validated offline by resource servers, **deleting the local web session does not invalidate the JWT** before `exp`.

Choose controls per threat model:

- Short access token TTLs.
- Refresh token rotation/revocation.
- Online token introspection or authorization checks when needed.
- Revocable session/token-family state in a store.
- Sender-constrained tokens (e.g., mTLS-bound or DPoP where supported) to curb replay.
- Resource servers checking current authorization/lifecycle state for sensitive actions.

### 13.2. Refresh Token Rotation and Inactivity

An issuer can govern refresh tokens via:

- Absolute expiry.
- Inactivity window.
- Rotation and reuse detection.
- Client/device/session binding.
- Revocation on logout or security events.
- Token family invalidation.

**Successful refresh does not prove an active human user**; an SPA auto-refreshing every few minutes can keep a token family alive after the user leaves if issuer policy does not track real inactivity appropriately.

### 13.3. Timeline Example

```text
Local app idle timeout:       15 minutes
Access token expiration:       5 minutes
Refresh token inactivity:     60 minutes (if supported by issuer)
Refresh token absolute limit:  8 hours (example)

User leaves desk at 09:10.

09:15: Access token expires.
09:15: Background refresh requests new token.
09:25: Local app session must expire (15 minutes after 09:10).
```

If the refresh token stays usable, new access tokens can keep getting minted past app idle expiry unless the architecture binds refreshing to an **active session** or revokes the token family on idle expiry. Design and test this explicitly.

### 13.4. Do Not Confuse ID Tokens with Access Tokens

In OIDC, the **ID Token** is an authentication assertion sent to the RP per protocol; it **is not a token meant by default as an API bearer credential**. Resource servers must validate appropriate access tokens for issuer, audience, expiry, scope, and required claims. Idle timeout is a separate session rule; you cannot infer from `id_token.exp` that the local session must expire at that exact instant.

## 14. APIs, Mobile Apps, and Offline State

### 14.1. Browser vs. Native/Mobile Clients

Mobile apps may:

- Store tokens in platform secure storage.
- Transition between background and foreground frequently.
- Lack web-style cookie sessions.
- Sync upon reconnecting and issue background requests.
- Operate offline for periods of time.
- Require app unlock/biometrics or step-up upon returning.

Idle timeout policies can combine **local app lock** with **server authorization session/token TTLs**, yet local screen lock must never be mistaken for server-side revocation.

### 14.2. Offline Apps Cannot Fetch Fresh Server Time

An offline app cannot prove token/state validity at the backend after a Leaver event. Upon reconnecting, the server must:

- Verify tokens/sessions remain valid at current time.
- Apply updated JML and policies.
- Reject out-of-policy offline commands/data merely because they were queued earlier.
- Resolve conflicts between valid and rejected operations.
- Minimize sensitive cached data per policy.

If offline reads are permitted, assess **data-at-rest, app locks, and remote wipe** separately; backend idle timeout does not wipe cached local data.

### 14.3. Non-Interactive API Clients

A backend calling APIs with client credentials **has no human presence**. "User inactivity" does not directly apply. Instead manage:

- Token TTL.
- Key/certificate rotation.
- Purpose-built workload leases/heartbeats.
- Service principal owner/lifecycle.
- Authorization scope/audience.
- Revocation on workload decommission or credential compromise.

Do not force a 15-minute human idle timeout onto every machine-to-machine call without understanding the workload pattern.

## 15. Distributed Session Stores and Consistency

### 15.1. Why Multiple Nodes Introduce Bugs

Suppose an application runs three backend nodes sharing Redis or a database session store. Concurrent requests can:

- Read stale `lastActivityAt`.
- Race to refresh TTLs.
- Have one node process logout while another updates activity.
- Have a node miss a Leaver event.
- Read from a stale Redis replica.
- Re-insert an expired record without checking.

### 15.2. Atomicity Rules

When renewing activity:

1. Read session state from a sufficiently consistent source.
2. Check not revoked and not expired per trusted time.
3. Verify the request qualifies for renewal.
4. Perform a conditional update/transaction or suitable atomic script.
5. Never extend absolute lifetime.
6. Never resurrect deleted records or tombstones.
7. If update fails due to version/state change, re-evaluate from authoritative state.

### 15.3. Rejecting Late Updates

Example:

```text
09:00:00  Node A reads ACTIVE(version=10).
09:00:01  Node B revokes session -> REVOKED(version=11).
09:00:02  Node A attempts touch with expectedVersion=10.
09:00:02  Store rejects: version mismatch / no longer ACTIVE.
```

Never run a blind `SET session = {oldState + updatedTimestamp}` ignoring newer state. When sessions sit in distributed caches, expiration requires **consistency strong enough for the risk tier**.

### 15.4. Redis TTL and Absolute Caps

If storing records with an idle-based TTL, each activity can refresh the TTL, yet must still enforce:

```text
newIdleExpiresAt = min(now + idleTimeout, absoluteExpiresAt)
```

Note that a key can be evicted or lost in failover, causing early logouts; that is an availability issue. **Never recreate a new session from an old cookie when the store misses the record** just to mask cache drops.

### 15.5. Revocation Propagation

In multi-region systems:

- Session revocations must replicate to regions serving the session.
- Measure propagation latency.
- Privileged resources may require online verification instead of long caches.
- During store partitions, fail-open/fail-closed behavior must follow risk policy.
- Without sufficient state evidence, never report `REVOKED_EVERYWHERE`.

## 16. Protecting Logout, Idle Expiry, and Session Security

### 16.1. Explicit Logout

When a user clicks logout:

- Invalidate the application session server-side.
- Clear cookies per browser/mechanism rules.
- Revoke/clear refresh tokens or token families if required by design.
- Close WebSocket/streaming channels or block further actions.
- If using IdP logout, follow supported protocols.
- Audit the event and reason.
- Never assume all SaaS apps are logged out because one app finished logout.

### 16.2. Idle-Triggered Logout

A backend can:

1. Receive a request after the idle deadline and reject it.
2. Mark the session expired / invalidate the record / write a tombstone.
3. Revoke associated token families if controlled by the app and mandated by policy.
4. Return a response indicating reauthentication is needed.
5. Return no sensitive resource data.
6. Clear or expire browser cookies appropriately.
7. Log `SESSION_IDLE_EXPIRED` with timestamp and correlation.

Deleting the cookie is not the sole condition; **server state must be rendered unusable**.

### 16.3. Preventing Session Hijacking

Idle timeout pairs with:

- HTTPS, `Secure` cookies, `HttpOnly`, and CSRF defenses.
- Rotating session IDs after login/privilege transitions.
- MFA/step-up for high-risk actions.
- Appropriate device/context checks.
- Concurrent session visibility and selective revocation if required.
- Risk-based auditing of session anomalies.
- Bounded access token TTLs and secure storage.
- Absolute lifetimes.

If an attacker **continuously uses a stolen session**, idle timeout alone will not catch it. Anomaly detection, revocation, and other security controls are essential.

## 17. Risk-Based Idle Timeout, Step-Up, and PAM

### 17.1. Policy Tiering Example

| Session Type | Illustrative Idle Timeout | Additional Controls |
|---|---|---|
| Routine dashboard | 30 minutes | Absolute cap, cookie security. |
| Sensitive finance/PII | 15 minutes | MFA/fresh auth for sensitive exports. |
| IAM administrator portal | 10 minutes | Step-up, device policy, audit. |
| PAM privileged session | 5–10 minutes per action | PAM active TTL, session recording, revocation. |
| Kiosk/shared workstation | 2–5 minutes | Screen lock/UI clear, strong reauth. |
| Long-running operational task | Per threat model | Per-action checks; never sustain privileged session via heartbeats. |

**These are design examples only**, not mandatory benchmark figures. For accessibility, long-focus tasks, or offline devices, balance usability/availability while controlling risk.

### 17.2. Dynamic Policy

Lifetimes may adjust dynamically based on:

- Resource sensitivity.
- Role/privilege level.
- Device posture.
- Authentication assurance/freshness.
- Network context.
- Whether the user is employee/contractor/admin.
- Managed vs. unmanaged device.
- Incident/risk state.
- Tenant/project policy.
- Active JIT privileged elevation.

When policy tightens mid-session, specify whether to **reapply immediately**, wait for an approved grace window, or force reauthentication per risk. Never leave old permissive policies intact when privilege increases.

### 17.3. Step-Up Does Not Create an Unlimited New Session

A user holds a valid web session and completes extra authentication for a large transfer. Successful step-up can refresh **authentication freshness** or spawn a privileged sub-session. It **must not automatically reset** the original session's absolute lifetime; define strict rules so sessions never live forever.

### 17.4. PAM/PIM and Privilege Activation

An idle timeout at a PAM broker can terminate an **inactive privileged interactive session**. Meanwhile:

- JIT activation carries its own absolute TTL.
- Eligible roles may exist without being active.
- Targets may retain direct grants/sessions if revocation fails.
- Session recording/alerts have independent scope.
- Break-glass follows emergency policy, not an exemption from all timeouts.

For example, PAM displays `SESSION_CLOSED` while the target SSH session remains active; that is an effective-access **finding**, not proof of completion.

### 17.5. SoD in Session Administration

An administrator must not be able to unilaterally:

- Raise their own account's idle timeout to infinite.
- Disable auditing/revocation.
- Approve their own PAM elevation when policy prohibits it.
- Delete residual-session findings.

Policy administration, operations, auditing, and exceptions should follow **Segregation of Duties (SoD)**.

## 18. Idle Timeout in Joiner–Mover–Leaver (JML)

Sessions do not exist independently of identity. In **Joiner–Mover–Leaver**, subject status can change **while a session is still active**. Therefore IAM policies must prioritize authoritative lifecycle state over merely watching the idle clock.

### 18.1. Joiner — First Login and Pre-Eligible Sessions

When a new employee is hired:

1. HRIS creates an identity with verified start date and manager.
2. IAM/IdP creates accounts or prepares provisioning.
3. RBAC/ABAC calculates entitlements appropriate to role and effective date.
4. App accounts may be pre-created, yet business permissions need not open before the start date.
5. Once the Joiner is eligible, apps create sessions under authentication policy.
6. Idle and absolute session deadlines start per defined rules.
7. Logins from non-compliant devices or pre-ACTIVE accounts must be blocked if policy requires.
8. Audit stores identity mapping and session grant time.

A newly created session **cannot bypass the employment start date** merely because a valid SSO token exists.

### 18.2. Mover — Mid-Session Role Change

Suppose an employee transfers from Support to Finance. A Support app session opened earlier may hold:

- Cached Support groups.
- Pre-Mover ABAC/PDP authorization decisions.
- Access tokens carrying Support scopes.
- Stale SaaS application roles.
- Export permissions in an open session.
- Old PAM/JIT roles.

When Mover takes effect:

1. Ingest the authoritative event with version/`effectiveAt`.
2. Recompute desired entitlements.
3. Remove no-longer-valid groups/roles per lifecycle policy.
4. Revoke or refresh the authorization context of affected sessions.
5. Handle issued access tokens/sessions tied to old permissions.
6. Consider requiring reauthentication/step-up for new roles.
7. Sync targets via supported connectors and verify reality.
8. Never wait 15/30 minutes for idle timeout to see if old permissions stop working.

If old permissions are high risk, policy can demand **immediate session invalidation** or PEP blocking before connectors finish.

### 18.3. Leaver — Never Wait for Idle Timeout

Once HRIS confirms an effective Leaver:

- User accounts are disabled per policy.
- IdP blocks new authentication and handles revocable sessions/tokens.
- Internal apps revoke associated local sessions.
- APIs/resource servers deny invalid permissions.
- SCIM/connectors deprovision target accounts/groups where supported.
- PAM/PIM revokes personal eligible and active privileged roles.
- WebSockets/live connections are closed or stripped of access.
- Refresh tokens, API keys, and active sessions are handled separately.
- Audit/reconciliation checks real effective permission paths.

**A Leaver session with 12 minutes of idle time left does not mean the person may use those 12 minutes.** Idle timeout is only a **fallback** bound when revocation events are lost or delayed, never a substitute for the Leaver workflow.

### 18.4. Rehire — Never Resurrect Historical Sessions

If a former employee returns with the same email, the system must:

- Link identities via authoritative sources, not solely by email.
- Compute fresh entitlements from current job and contract.
- Never restore session IDs/tokens from the prior tenure.
- Never reuse out-of-policy historical approvals/roles.
- Establish fresh authentication sessions after required proofing and enrollment.
- Review secondary accounts and service credentials previously managed by the person.

### 18.5. JML and Session Matrix

| Event | Open Session | Expected Action |
|---|---|---|
| Joiner not yet ACTIVE | Authentication attempt | DENY per lifecycle policy. |
| Joiner ACTIVE | No session yet | Create new session if authn/authz pass. |
| Mover changes department | Session holds old role | Revalidate/invalidate old permissions per risk. |
| Mover gains privilege | Regular session active | Separate step-up/PAM activation if policy requires. |
| Leaver effective | Web/API/SSO sessions exist | Revoke/block per policy immediately; do not wait for idle. |
| Contractor expired | Session may not be idle | Block once contract expiry takes effect. |
| Device LOST | User still ACTIVE | Revoke/restrict sessions bound to device trust. |
| Rehire | Historical session/tokens in cache | Reject reuse; establish fresh context. |
| PAM activation revoked | Tab/PAM session open | Block privileged actions; verify target. |

### 18.6. Event Versioning and Out-of-Order Messages

```text
Version 73: ACTIVE, team=SUPPORT
Version 74: ACTIVE, team=FINANCE
Version 75: TERMINATED

Processor already applied version 75:
  -> sessions revoked
  -> principal not eligible

Message version 74 arrives late:
  -> DO NOT create session / refresh Finance rights
  -> DO NOT reopen removed roles
```

Require source version, `effectiveAt`, idempotency, and current-state validation. **Session stores must never let stale Mover events clear revoked status.**

## 19. Proactive Revocation and Residual Access Consequences

### 19.1. Idle Expiration vs. Security Revocation

| Event | Cause | Expectation |
|---|---|---|
| **IDLE_EXPIRED** | No meaningful activity within window. | Session no longer usable. |
| **ABSOLUTE_EXPIRED** | Exceeded session lifetime ceiling. | Reauthentication per policy. |
| **USER_LOGOUT** | User explicitly ended session. | Local session revoked; tokens handled if managed. |
| **ADMIN_REVOKE** | Security/IAM terminated session. | Early block per authority. |
| **LEAVER_REVOKE** | Lifecycle change. | Revoke all access paths for ineligible user. |
| **DEVICE_RISK_REVOKE** | Device LOST/compromised. | Block device/context-bound sessions. |
| **PAM_EXPIRED** | JIT activation TTL elapsed. | Block privileged actions, not just UI tabs. |
| **TOKEN_COMPROMISE** | Suspected credential leak. | Revoke token family/sessions per scope. |

### 19.2. Challenges with Stateless JWTs

If a bearer JWT has been issued and the resource server validates only signature/`exp` offline:

```text
IAM: user TERMINATED
Application: local cookie session REVOKED
Resource Server: JWT has 5 minutes left, offline signature check PASSES
```

The resource server **may still grant access unless it checks current policy/lifecycle**. Solutions depend on architecture:

- Short JWT TTLs to bound residual windows.
- Token introspection/online authorization for sensitive operations.
- Revocation lists or token/session versions at resources.
- Authz decisions consulting sufficiently fresh HRIS/IAM state or PEP policy.
- Blocking refresh tokens and rotating token families.
- Sender-constrained tokens reducing bearer replay.

Do not claim "JWTs cannot be revoked": state/denylists/introspection can work; however, **a self-contained JWT already issued and verified purely offline will not invalidate itself before expiry**.

### 19.3. Session Invalidation May Not Stop In-Flight Operations

A long export request can begin before logout/expiry and continue executing:

- Initial authentication already passed.
- Session is revoked mid-execution.
- Background workers may use service credentials or authorization snapshots.

Define **authorization checkpoints**:

- At job creation.
- Before sensitive actions/commits.
- Across stage transitions or data exports.
- At result delivery/download.
- When Leaver/security revocation requires task cancellation.

No single "abort every running job on logout" policy fits all transactions, yet **continuing to access unauthorized data** must be prevented.

### 19.4. States That Should Be Distinguished

```text
ACTIVE
  -> IDLE_EXPIRED
  -> ABSOLUTE_EXPIRED
  -> REVOKED_BY_USER
  -> REVOKED_BY_SECURITY
  -> REVOKED_BY_LIFECYCLE

Reconciliation outcomes:
  EFFECTIVE_ACCESS_DENIED
  EFFECTIVE_ACCESS_STILL_ALLOWED
  UNKNOWN_COVERAGE
```

These are two separate axes: session lifecycle vs. **proof that targets actually block access**. A `REVOKED` session in the IAM portal does not prove every resource server returns DENY.

## 20. IdP/SSO, SCIM, and Effective Target Access

### 20.1. SCIM Is Not a Global Session Management Protocol

**System for Cross-domain Identity Management (SCIM)** is commonly used to sync Users/Groups and attributes to supporting applications. On Leaver:

```text
HRIS TERMINATED
  -> IAM desired access = revoke
  -> IdP disable / groups updated
  -> SCIM PATCH active=false or group changes if supported
  -> SaaS account/role state changes
  -> SaaS sessions/tokens handled by its capabilities/policy
  -> target readback + access verification
```

SCIM `active=false` **does not guarantee every SaaS immediately ends sessions or revokes OAuth tokens**. Depending on the target, use admin APIs, logout protocols, token revocation, or wait out bounded lifetimes. Document and verify all limitations.

### 20.2. RBAC, ABAC, and Session Context

**RBAC** determines permissions by role; **ABAC** combines subject/resource/action/environment attributes. A session may cache:

- Role IDs.
- Department.
- Manager/tenant.
- Device posture.
- Authorization decisions.
- MFA assurance.
- Risk level.

When attributes change, cached decisions turn stale. Policies must specify:

- Refresh attributes every request or via cache TTL?
- When is authorization context refreshed?
- Which events invalidate the session?
- When is reauthentication or step-up required?
- How are stale privileges blocked if a policy source fails?

### 20.3. Example of ABAC Combined with Idle Timeout

```text
PERMIT finance.report.export if:
  session.status == ACTIVE
  AND now < session.idleExpiresAt
  AND now < session.absoluteExpiresAt
  AND subject.lifecycleState == ACTIVE
  AND subject.tenant == report.tenant
  AND subject.role contains report-exporter
  AND session.authenticationFreshness satisfies policy
  AND deviceRisk is acceptable
```

**Valid idle status is merely one prerequisite**; it never overrides owner, role, tenant, or data policies.

### 20.4. Direct Permissions and Cached Sessions

A target may retain access via:

- Local roles unsynchronized with IdP.
- Nested group memberships.
- Session caches.
- Direct API keys.
- Unexpired refresh/access tokens.
- PAM privileged grants.
- Resource-specific ACLs.

Reconciliation must verify **effective access paths**, not just that the user is locked in the IdP or that a local cookie expired.

## 21. Service Accounts, Workload Identities, and Machine Sessions

### 21.1. Never Mechanically Apply Human Idle Timeouts

A service account running a sync job every two hours has no "human sitting at a keyboard." Applying a 15-minute browser-style inactivity timeout breaks the service or encourages insecure keep-alives.

Better controls generally include:

- Machine identities decoupled from human identities.
- Client credentials or workload federation per supported mechanism.
- Appropriate access token/certificate TTLs.
- Scoped audiences/permissions.
- Secret/key rotation.
- Service owner and documented purpose.
- Workload lifecycle and decommissioning.
- Resource authorization following least privilege.
- Protocol-level connection/session timeouts if needed.
- Auditing jobs/runs, last-used timestamps, and anomalous activity.

### 21.2. Connection Idle Differs from Entitlement Expiry

A workload's gRPC/TCP connection can close after 10 minutes of silence to conserve resources, while the **service account remains valid** to open a new connection per policy.

Conversely, an open mTLS connection may need termination when its workload identity is revoked, even while sending heartbeats. Separate **transport idle**, **credential lifetime**, **authorization policy**, and **workload ownership**.

### 21.3. Service Owner Leaver

If an automation creator leaves the company:

1. Revoke personal permissions, admin sessions, and personal API credentials held by the person.
2. Identify which workload and owning team own the service principal.
3. Check whether the Leaver could read workload secrets/tokens.
4. Transfer ownership to an authorized team/maintainer.
5. Rotate credentials if risk assessment warrants it.
6. Never delete valid service accounts just because the creator became a Leaver.
7. Verify workloads and targets still satisfy least privilege/SoD.
8. Remove the principal when the workload reaches end-of-life.

### 21.4. Sessions of Bots/Agents Acting on Behalf of Humans

An agent may perform actions on a user's behalf (delegated access). Establish:

- Acting workload identity.
- Human delegator/beneficiary.
- Delegation scope and consent/authorization.
- Human session idle/absolute expiry if applicable.
- Delegated token expiry and revocability.
- Coupling to the human owner's JML status.
- Clear audit showing who granted authority and what the agent executed.

An agent should not keep a human session alive indefinitely solely through background requests.

## 22. Versioned Timeout Policies and Configuration

### 22.1. Design-Oriented YAML Sample

```yaml
policyId: web-session-risk-v5
version: 5
time:
  idleTimeoutMinutes: 15
  absoluteLifetimeHours: 8
  warningBeforeExpirySeconds: 60
activity:
  touchOn:
    - USER_INITIATED_BUSINESS_ACTION
    - AUTHORIZED_EXPLICIT_KEEP_ALIVE
  ignore:
    - BACKGROUND_POLL
    - TOKEN_REFRESH
    - WEBSOCKET_PING
  maxKeepAliveRequestsPerMinute: 2
reauthentication:
  onIdleExpiry: REQUIRED_FOR_HIGH_RISK
  onPrivilegeElevation: STEP_UP_REQUIRED
jml:
  revokeOnLeaver: true
  revalidateAfterMover: true
security:
  serverSideEnforcement: true
  absoluteCapCannotBeExtendedByTouch: true
  requireCsrfForCookieStateChange: true
audit:
  recordExpiryReason: true
  correlateTokenAndSession: true
```

This is **pseudoconfig**, not a YAML schema for Spring Security, an IdP, or an IAM vendor. Values like 15 minutes / 8 hours / 60 seconds are for learning only. Real systems must define semantics for `AUTHORIZED_EXPLICIT_KEEP_ALIVE` and who may edit policies.

### 22.2. Session Policies Need Owners

Records should capture:

- Policy ID and version.
- Application/resource/tenant scope.
- Risk tier.
- Idle/absolute durations.
- Qualifying extension activities.
- Reauthentication/step-up rules.
- Handling of still-active SSO sessions.
- Logout/session revocation propagation.
- JML triggers.
- Business owner and Security approval.
- Exceptions and expiry dates.
- Monitoring/verification requirements.

If policy tightens from 30 minutes to 10 minutes, specify how **existing sessions** are treated; never let behavior vary randomly across nodes/code paths without auditability.

### 22.3. Time-Bound Exceptions

Exceptions may be needed for:

- Accessibility or long data-entry workflows.
- Offline operating environments.
- IdP/session store outages.
- Conference/kiosk needs under dedicated policy.
- Background automation already separated into machine identities.

Exceptions require **scope, risk owner, TTL, compensating controls, and review schedules**. Never grant `idleTimeout=INFINITE` to admin accounts out of convenience.

## 23. `SessionRecord` Data Model

### 23.1. Minimum Attributes

```json
{
  "sessionIdHash": "opaque-session-lookup-reference",
  "subjectId": "person-1045",
  "idpIssuer": "https://idp.example.invalid",
  "idpSubjectRef": "stable-subject-reference",
  "applicationId": "finance-portal",
  "tenantId": "tenant-a",
  "createdAt": "2026-12-01T09:00:00+07:00",
  "lastMeaningfulActivityAt": "2026-12-01T09:10:00+07:00",
  "idleTimeoutSeconds": 900,
  "absoluteExpiresAt": "2026-12-01T17:00:00+07:00",
  "state": "ACTIVE",
  "revision": 6,
  "authenticationAt": "2026-12-01T09:00:00+07:00",
  "policyId": "web-session-risk-v5",
  "policyVersion": 5,
  "deviceReference": "managed-device-01"
}
```

This is an illustrative schema. `sessionIdHash` is purely a representational reference, **not suggesting storing every real token with an uncontrolled hash**. Real session IDs must be generated with strong randomness; storage/lookup/revocation must fit the architecture.

### 23.2. Why Is `revision` Needed?

Revisions help:

- Block stale activity updates after logout.
- Coordinate concurrent node access to the session.
- Mark session policy changes.
- Distinguish an old session ID from a newer session.
- Correlate audit records consistently.

A session ID should still be rotated or regenerated when policy/session fixation defense requires; **`revision` does not replace session ID rotation**.

### 23.3. Do Not Store Everything in Cookies

Putting `lastActivityAt` in a cookie and letting the client increment timestamps is unsafe if the server trusts unprotected input. Even with signed cookies, **stateless token models** still require ways to block immediately on logout/Leaver and avoid uncontrolled refreshes. Signed tokens can combine TTLs, session identifiers, and server state, provided revocation semantics are clearly defined.

## 24. Java: Implementing Clear Idle Timeout Policy Semantics

The following examples use modern Java with `Instant`, `Duration`, and `Clock`. They are **logic sketches**, not a complete security framework, and **must not be deployed directly to production without persistent storage, transactions, authz, CSRF, and integration tests**.

### 24.1. Policy and Session Data

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

record SessionPolicy(
    Duration idleTimeout,
    Duration absoluteLifetime
) {
    SessionPolicy {
        if (idleTimeout.isZero() || idleTimeout.isNegative()) {
            throw new IllegalArgumentException("idleTimeout must be positive");
        }
        if (absoluteLifetime.isZero() || absoluteLifetime.isNegative()) {
            throw new IllegalArgumentException("absoluteLifetime must be positive");
        }
    }
}

record SessionSnapshot(
    String sessionId,
    String subjectId,
    Instant createdAt,
    Instant lastMeaningfulActivityAt,
    boolean revoked,
    long revision
) {}
```

In production, `sessionId` must not appear in logs or API payloads; the storage layer uses protected identifiers only as needed.

### 24.2. Computing Deadlines and Checking Validity

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

final class IdleTimeoutPolicy {
    private final Clock clock;
    private final SessionPolicy policy;

    IdleTimeoutPolicy(Clock clock, SessionPolicy policy) {
        this.clock = clock;
        this.policy = policy;
    }

    Instant idleDeadline(SessionSnapshot session) {
        return session.lastMeaningfulActivityAt()
            .plus(policy.idleTimeout());
    }

    Instant absoluteDeadline(SessionSnapshot session) {
        return session.createdAt()
            .plus(policy.absoluteLifetime());
    }

    Instant effectiveDeadline(SessionSnapshot session) {
        Instant idle = idleDeadline(session);
        Instant absolute = absoluteDeadline(session);
        return idle.isBefore(absolute) ? idle : absolute;
    }

    boolean isActive(SessionSnapshot session) {
        if (session.revoked()) {
            return false;
        }
        Instant now = clock.instant();
        return now.isBefore(effectiveDeadline(session));
    }

    boolean canExtend(SessionSnapshot session) {
        return isActive(session);
    }
}
```

Here `now == deadline` counts as expired because `Instant.isBefore` returns false. This snippet omits lifecycle state, policy-version revalidation, and token revocation; those conditions must be enforced additionally.

### 24.3. Testing with a Fixed `Clock`

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

public class IdleExample {
    public static void main(String[] args) {
        Instant created = Instant.parse("2026-12-01T02:00:00Z");
        Instant lastActivity = Instant.parse("2026-12-01T02:10:00Z");
        SessionPolicy policy = new SessionPolicy(
            Duration.ofMinutes(15),
            Duration.ofHours(8)
        );
        SessionSnapshot session = new SessionSnapshot(
            "synthetic-test-session",
            "person-1045",
            created,
            lastActivity,
            false,
            7L
        );

        Clock beforeExpiry = Clock.fixed(
            Instant.parse("2026-12-01T02:24:59Z"),
            ZoneOffset.UTC
        );
        Clock exactlyExpired = Clock.fixed(
            Instant.parse("2026-12-01T02:25:00Z"),
            ZoneOffset.UTC
        );

        assert new IdleTimeoutPolicy(beforeExpiry, policy)
            .isActive(session);

        assert !new IdleTimeoutPolicy(exactlyExpired, policy)
            .isActive(session);
    }
}
```

Note that Java `assert` only executes when assertions are enabled (`-ea`); unit tests should use JUnit or the project's assertion library. **Never use real session IDs or credentials in fixtures/logs.**

### 24.4. Atomic Touch Pseudocode

```text
touchSession(sessionId, expectedRevision, activityClass):
    now = trustedClock.now()
    require(activityClass in policy.meaningfulActivityTypes)

    atomic transaction:
        session = readForUpdate(sessionId)

        if session missing or session.state != ACTIVE:
            return SESSION_NOT_ACTIVE

        if session.revision != expectedRevision:
            return RETRY_WITH_CURRENT_STATE

        if now >= session.createdAt + absoluteLifetime:
            mark ABSOLUTE_EXPIRED
            return SESSION_EXPIRED

        if now >= session.lastMeaningfulActivityAt + idleTimeout:
            mark IDLE_EXPIRED
            return SESSION_EXPIRED

        if currentLifecycleState(session.subjectId) not eligible:
            mark REVOKED_BY_LIFECYCLE
            return SESSION_REVOKED

        if !currentPolicyAllowsSession(session):
            return DENY_OR_REAUTH

        session.lastMeaningfulActivityAt = max(
            session.lastMeaningfulActivityAt, now
        )
        session.revision += 1
        session.effectiveExpiresAt = min(
            session.lastMeaningfulActivityAt + idleTimeout,
            session.createdAt + absoluteLifetime
        )
        persist(session)
        return UPDATED
```

This is **pseudocode**. In distributed systems, `currentLifecycleState` lookup may need controlled caching or authorization dependencies; transactions must avoid races with revocations in other systems. Do not naively embed HRIS RPCs inside long-held DB transactions; design freshness and consistency appropriately.

### 24.5. Evaluating an API Request

```text
handleBusinessRequest(httpRequest):
    principal = authenticateRequest(httpRequest)
    session = loadSession(principal.sessionReference)

    if !sessionIsActiveUnderCurrentPolicy(session):
        invalidateIfNeeded(session)
        return 401_AUTHENTICATION_REQUIRED

    if !authorize(principal, httpRequest.action, httpRequest.resource):
        return 403_FORBIDDEN

    if isAllowedMeaningfulActivity(httpRequest, principal):
        conditionalTouchSession(session)

    return executeAuthorizedBusinessAction()
```

Ensure `conditionalTouchSession` detects state changes prior to execution; for sensitive actions, recheck or maintain suitable transaction/authorization consistency. `401` typically signals fresh authentication is required; `403` means insufficient permissions despite valid authentication. HTML browser endpoints may redirect to login, while JSON APIs should avoid returning inappropriate HTML redirects.

### 24.6. Spring Boot / Spring Session: Mind Framework Behavior

Session timeouts can be configured at the **Servlet container** or **Spring Session** depending on stack, yet:

- Many session frameworks update **last accessed** on every request they receive.
- Default idle timeout settings may not separate **meaningful user activity** from polling.
- If activity filtering is required, design suitable filters/routes/state logic and verify the exact framework/version behavior.
- Setting `server.servlet.session.timeout` does not govern OAuth tokens or IdP sessions.
- Never trust stale roles in Spring Security's `SecurityContext` after Mover; configure policy/reauth appropriately.

Always **test behavior in practice** rather than assuming a `"15m"` property protects every path.

## 25. API Responses and Client Behavior After Idle Expiry

### 25.1. Sample API Response

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://example.invalid/problems/session-expired",
  "title": "Session expired",
  "status": 401,
  "detail": "Reauthentication is required."
}
```

This is a **representational example**; `example.invalid` is not a live endpoint. Never include tokens or sensitive session details in responses. Applications can use internal error codes to distinguish `IDLE_EXPIRED` from `ABSOLUTE_EXPIRED` without leaking internals to attackers.

### 25.2. Frontend Handling of Expiration

Upon receiving 401/session-expired:

1. Stop sending new requests carrying the expired context.
2. Do not retry infinitely with the same cookie/token.
3. Clear sensitive UI state if policy requires.
4. Preserve drafts if a safe mechanism is designed.
5. Direct the user to appropriate login/reauth.
6. Upon establishing a new session, fetch current permissions and data per policy.
7. Never automatically replay wire transfers, deletions, or admin commands without user confirmation/idempotency.

### 25.3. Distinguishing 401 and 403

- **401:** Request lacks valid authentication or requires reauthentication, such as session expiration.
- **403:** Principal is authenticated, yet policy forbids the action/resource.
- **429:** Rate limits may apply to extension endpoints, not session expiration itself.
- **5xx:** Server/session store errors; never treat as authenticated success.

Some products use non-standard `440 Login Timeout`; if used, document clearly for clients. Do not assume `440` is a standard HTTP status understood everywhere.

## 26. Testing Idle Timeout: Unit and Integration

A solid test suite covers **time boundaries, request semantics, distributed races, SSO, and target authorization**, not just checking whether a UI dialog pops up after 15 minutes.

### 26.1. Time Boundary Matrix

| Test ID | Scenario | Expected |
|---|---|---|
| `IDLE-01` | 1 ms before idle deadline. | Session valid if no other DENY condition applies. |
| `IDLE-02` | At exact idle deadline. | EXPIRED per defined boundary rule. |
| `IDLE-03` | 1 ms after idle deadline. | 401/reauth; does not extend. |
| `IDLE-04` | Meaningful action while session active. | Extends idle deadline per policy. |
| `IDLE-05` | Meaningful action after expiry. | DENY; no resurrection. |
| `IDLE-06` | Activity near absolute deadline. | Never exceeds absolute cap. |
| `IDLE-07` | At absolute deadline. | Expired even if user just interacted. |
| `IDLE-08` | Browser clock tampered with. | Does not alter server decision. |
| `IDLE-09` | App displays different timezone. | Server deadline unchanged. |
| `IDLE-10` | Session policy changes mid-session. | Behavior matches version/risk policy. |
| `IDLE-11` | Clock skew between nodes. | No session outlives designed limits. |
| `IDLE-12` | Session key evicted from cache. | Never auto-creates new session from old cookie. |

### 26.2. Meaningful Activity Matrix

| Test ID | Scenario | Expected |
|---|---|---|
| `IDLE-13` | Authenticated user opens a record. | May touch per policy. |
| `IDLE-14` | Notification poll every 30 seconds. | Does not extend session. |
| `IDLE-15` | Silent token refresh every 5 minutes. | Does not auto-extend local idle. |
| `IDLE-16` | WebSocket heartbeat. | Does not auto-extend human session. |
| `IDLE-17` | Server-sent events or long polling. | Not automatically treated as user presence. |
| `IDLE-18` | User explicitly clicks "Continue" before expiry. | Extends if policy/absolute cap/CSRF pass. |
| `IDLE-19` | Client spoofs `isActive=true`. | Server does not trust self-asserted flag alone. |
| `IDLE-20` | Repeated 401/403 requests. | Do not keep session alive against policy. |
| `IDLE-21` | Background tab auto-prefetches. | Not counted as meaningful activity. |
| `IDLE-22` | Auto-save running for hours without interaction. | Does not bypass absolute/idle policy. |
| `IDLE-23` | Form holds draft at expiry. | Does not submit action post-expiry; safe UX handling. |
| `IDLE-24` | Keep-alive endpoint hit by CSRF/replay. | DENY / no unintended extension. |

### 26.3. Session Security Matrix

| Test ID | Scenario | Expected |
|---|---|---|
| `IDLE-25` | Browser cookie valid, server session expired. | API rejects. |
| `IDLE-26` | Tampered cookie / fake ID. | Auth fails; no session created. |
| `IDLE-27` | Pre-login session ID reused post-login. | Session fixation control enforced per policy. |
| `IDLE-28` | Logout occurs while another request touches. | No session resurrection. |
| `IDLE-29` | Two nodes touch session concurrently. | Atomic consistent result. |
| `IDLE-30` | Redis/cache partition. | Follows failure policy; never unconditionally fail-open. |
| `IDLE-31` | JWT token unexpired yet session revoked. | Sensitive resources block per committed revocation design. |
| `IDLE-32` | Refresh token used after local logout. | Revoked/blocked if policy requires. |
| `IDLE-33` | Session revoked from security console. | Target/app blocks within SLA. |
| `IDLE-34` | Remember-me token restores session without reauth. | Enforces authentication freshness policy. |

### 26.4. IdP/JML/Privileged Matrix

| Test ID | Scenario | Expected |
|---|---|---|
| `IDLE-35` | App idle expired while IdP SSO still valid. | Can re-SSO; fresh-auth rule enforced properly. |
| `IDLE-36` | IdP session ended while app local still active. | Local policy still enforced independently. |
| `IDLE-37` | Late/duplicate logout event arrives. | Idempotent invalidation. |
| `IDLE-38` | Joiner creates session before start date. | No business access opened against policy. |
| `IDLE-39` | Mover changes dept while session holds old role. | Revalidate/invalidate old permissions. |
| `IDLE-40` | Leaver while local session has 10 minutes left. | Revoked early; does not wait for timeout. |
| `IDLE-41` | Stale Mover event arrives after Leaver. | Does not restore active session/role. |
| `IDLE-42` | Contractor contract expires. | Session/resource access blocked per policy. |
| `IDLE-43` | PAM broker idle expires yet target SSH remains. | Finding; do not claim revocation verified. |
| `IDLE-44` | JIT role TTL expires while browser active. | Privileged action rejected. |
| `IDLE-45` | User clicks Extend after losing admin role. | Does not restore privilege. |
| `IDLE-46` | WebSocket opened before Leaver. | Connection/action blocked per risk policy. |
| `IDLE-47` | SCIM disables account yet SaaS API token remains. | Residual access detected/remediated. |
| `IDLE-48` | Service account job runs every 2 hours. | Governed by M2M token/owner policy; no bogus human UI idle. |

### 26.5. Illustrative E2E Test

```yaml
testId: IDLE-E2E-LEAVER-040
subjectId: person-test-1045
application: finance-reporting-test
session:
  idleTimeoutMinutes: 15
  absoluteLifetimeHours: 8
  createdAt: "2026-12-01T09:00:00+07:00"
  lastMeaningfulActivityAt: "2026-12-01T09:10:00+07:00"
event:
  type: LEAVER
  effectiveAt: "2026-12-01T09:12:00+07:00"
  sourceVersion: 75
actions:
  - at: "2026-12-01T09:11:00+07:00"
    request: REPORT_READ
    expected: ALLOW_IF_AUTHORIZED
  - at: "2026-12-01T09:12:01+07:00"
    request: REPORT_READ
    expected: DENY_BY_LIFECYCLE
  - at: "2026-12-01T09:13:00+07:00"
    request: SILENT_REFRESH
    expected: CANNOT_REESTABLISH_ACCESS
expected:
  applicationSessionRevoked: true
  targetReadbackVerified: true
  auditContainsCorrelationId: true
```

This is a **synthetic test fixture**, not a real IdP/SaaS interface. `DENY_BY_LIFECYCLE` assumes the event has been delivered and policy mandates immediate cutoff; production must measure **propagation latency and system limits**.

## 27. Real-World Scenario: Finance SPA and the Never-Expiring Session

### 27.1. Context

A Finance application uses:

- IdP/OIDC for login.
- Backend-for-Frontend storing session cookies.
- APIs serving sensitive data.
- SPA polling notifications every 30 seconds.
- Periodic silent token refresh.
- Expected idle timeout 15 minutes, absolute lifetime 8 hours.

The user logs in at 09:00, interacts last at 09:10, and leaves their desk.

### 27.2. Flawed Outcome in Initial Version

```text
09:10  User opens invoice (meaningful).
09:10:30  Notification poll -> middleware updates lastActivity.
09:11:00  Notification poll -> updates again.
...
10:30  Export API still returns data.
```

Root cause: middleware treated **every authenticated request** as user activity.

### 27.3. Remediation Design

1. Define an activity classifier by route/semantics.
2. Do not touch on background polls/refreshes.
3. Touch on valid business actions and controlled Extend button.
4. Enforce server-side idle deadlines.
5. Display pre-expiry warnings.
6. Upon expiration, API returns 401 and no data.
7. Never let silent SSO bypass fresh reauthentication when policy demands it.
8. Keep absolute lifetime and credential/token controls separate.
9. Test with background browser tabs and multiple tabs.

### 27.4. After Fix

```text
09:10  Last meaningful activity.
09:20  5-minute warning, if chosen by UX policy.
09:25  Idle deadline reached.
09:25  Local session invalidated.
09:26  Export API -> 401, no data.
09:26  Silent refresh -> cannot auto-restore local session.
```

The warning need not occur strictly at 09:20; these are illustrative timestamps. What matters is **API enforcement**, not just UI display.

### 27.5. Post-Fix Verification Questions

- Does polling stop once the session expires?
- Does the server handle cached sessions across multiple nodes accurately?
- Does SSO re-establish sessions without required reauthentication?
- How long do access tokens used directly outside the BFF remain valid?
- Do WebSockets/SSE keep streaming data?
- Are audits/timestamps recorded for idle expiry?

## 28. Real-World Scenario: Mover → Finance Then Leaver

### 28.1. Context

Employee **Lan** works in Support with ticket-reading permissions and an open browser session. Lan moves to Finance at 09:00, and later ends employment at another time. Systems include HRIS, IAM, IdP, SaaS CRM, Finance ERP, and PAM.

### 28.2. Mover

```text
08:50  Lan opens CRM session with Support role.
09:00  HRIS Mover event takes effect.
09:01  IAM computes new permissions; Support role must be removed.
09:02  CRM group sync updated.
09:03  Local CRM session still caches Support permissions.
09:04  Lan attempts to read a ticket outside Finance scope.
```

If CRM reads roles only from the 08:50 session without refreshing, Lan can keep accessing Support data until idle/absolute expiry. That is **stale authorization**, not just an idle timeout issue.

Approach:

- Invalidate/reload role claims on Mover.
- Check authorization directly at the PEP/resource.
- Revoke sensitive sessions or require reauthentication.
- Read back target groups/roles.
- Test old tokens/sessions directly on API paths.
- Block stale events from re-granting permissions.

### 28.3. Leaver

```text
Leaver Day:
  IAM subject = TERMINATED
  IdP disables login
  Application sessions are revoked
  PAM eligible/active privileges removed
  SaaS connector applies disable/group revoke
  Target readback and API authorization verified
```

If a SaaS app lacks a session revocation API and tokens may still remain valid, document **residual risk, expiry bounds, and compensating controls**. Never report "Leaver deprovisioned fully" based solely on IdP disablement.

### 28.4. What Must Be Measured?

| Metric | Meaning |
|---|---|
| Time to detect lifecycle event | From HRIS `effectiveAt` to IAM ingestion. |
| Session revocation propagation | From IAM revoke to app/PEP enforcement. |
| Stale authorization duration | Window where an action still gets ALLOW with old roles. |
| Access token residual lifetime | How long out-of-session tokens remain usable. |
| Session idle/absolute policy compliance | Inactive sessions expire properly. |
| Target verification coverage | How many targets verified actual/effective access. |

## 29. Privileged Scenario: PAM Session Idle Yet Target Remains Open

### 29.1. Context

An administrator uses PAM to open a server administration SSH session. PAM configures a 10-minute idle timeout and a 30-minute activation TTL. The user steps away after 5 minutes.

### 29.2. Separate States

```text
PAM web portal session:        ACTIVE / IDLE_EXPIRED
PAM broker interactive session: ACTIVE / TERMINATED
JIT role activation:            ACTIVE / EXPIRED
Target SSH session:             ACTIVE / CLOSED
Target privilege:               ALLOW / DENY
```

The portal session going idle does not guarantee the broker closed the terminal. Conversely, the broker closing SSH while the JIT role remains active in cloud APIs leaves another privileged path open.

### 29.3. End-to-End Verification

1. Start a test session via PAM in an authorized environment.
2. Confirm role activation and scope.
3. Remain inactive past the idle interval; avoid fake heartbeats.
4. Verify the broker terminates the session per policy.
5. Verify active/eligible roles against their independent TTL.
6. Attempt a now-unauthorized action via an approved test path.
7. Revoke any residual credentials/sessions.
8. Inspect target audits and PAM session recordings.
9. Close the finding only after target readback passes.

**Never test by locking critical production accounts or intentionally deleting data.** Use approved test targets/scopes, stop conditions, and observers.

## 30. Session Auditing, Telemetry, and Reconciliation

### 30.1. Events to Record

- `SESSION_CREATED`.
- `SESSION_MEANINGFUL_ACTIVITY` when needed without flooding logs.
- `SESSION_IDLE_WARNING` if tracking UX.
- `SESSION_IDLE_EXPIRED`.
- `SESSION_ABSOLUTE_EXPIRED`.
- `SESSION_REAUTH_REQUIRED`.
- `SESSION_REVOKED_BY_USER/SECURITY/LIFECYCLE`.
- `SESSION_EXTENSION_DENIED`.
- `TOKEN_REFRESH_DENIED` or reuse detection.
- `SESSION_ACTIVITY_RACE_REJECTED`.
- `PAM_SESSION_TERMINATED`.
- `TARGET_ACCESS_DENIED_AFTER_REVOKE`.
- `TARGET_ACCESS_STILL_ALLOWED`.
- `SESSION_COVERAGE_UNKNOWN`.

### 30.2. Sample Audit Record

```json
{
  "eventType": "SESSION_IDLE_EXPIRED",
  "eventId": "sess-audit-00981",
  "subjectId": "person-1045",
  "applicationId": "finance-portal",
  "tenantId": "tenant-a",
  "sessionRef": "nonsecret-session-audit-reference",
  "policyId": "web-session-risk-v5",
  "policyVersion": 5,
  "createdAt": "2026-12-01T09:00:00+07:00",
  "lastMeaningfulActivityAt": "2026-12-01T09:10:00+07:00",
  "expiredAt": "2026-12-01T09:25:00+07:00",
  "observedAt": "2026-12-01T09:25:01+07:00",
  "reason": "INACTIVITY_THRESHOLD_REACHED",
  "correlationId": "iam-session-corr-2210"
}
```

This is synthetic data. **Never log raw session IDs, cookies, access/refresh tokens, passwords, or private keys.** If correlation with token families is needed, use protected references with restricted viewer access.

### 30.3. "Expired" Event vs. Effective Deny

An expiration event in the application store proves **control-plane state**. To prove access denial:

- Send an appropriate test request to the API/resource post-expiry if test policy permits.
- Inspect roles/sessions on SaaS targets.
- Check WebSocket/SSH/PAM pathways.
- Verify refresh tokens cannot re-mint out-of-policy access.
- Document unobservable targets explicitly.
- Reconcile current JML state against authorization outcomes.

Only with sufficient data can you conclude **EFFECTIVE_ACCESS_DENIED** within the tested scope.

### 30.4. Operational KPIs

| KPI | Interpretation | Notes |
|---|---|---|
| **Idle expiration compliance** | Sessions expire within configured limits. | Segment by risk tiers. |
| **Background-activity extension rate** | Sessions extended by polling/refreshes. | Expected not to bypass idle. |
| **Absolute-lifetime compliance** | Sessions do not outlive ceiling. | Measure auto-reauth / session regeneration too. |
| **Session revoke propagation latency** | Time from IAM revoke to target DENY. | Critical for Leaver/PAM. |
| **Stale authorization after Mover** | Requests using old permissions post-transition. | Classify sensitive resources. |
| **401 due to idle / user friction** | Times users get cut off for inactivity. | Balance usability and security. |
| **Token residual access window** | Time tokens stay usable post-session/subject revoke. | Measure per resource server. |
| **Unknown session coverage** | Apps lacking session-revocation/observability. | Never report 100% compliance with blind spots. |
| **Session fixation/hijack findings** | Vulnerabilities around session IDs. | Do not substitute for revocation plans. |
| **High-risk session exceptions** | Special sessions extended beyond standard policy. | Require owner, expiry, audit. |

### 30.5. "0 Active Sessions" Rate Is Not Enough

An IAM dashboard may report zero IdP sessions for a Leaver. Yet if SaaS apps retain local sessions or independent API tokens, risk remains. A **reconciliation** program should report which systems are observable and which are UNKNOWN, rather than inferring the whole enterprise is logged out.

## 31. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| JavaScript countdown only. | APIs still serve data when browser scripts are disabled. | Enforce server-side before every action. |
| Every HTTP request touches session. | Polling keeps sessions alive forever. | Meaningful activity classification. |
| Sliding idle only, no absolute cap. | Sessions can live indefinitely. | Independent absolute lifetime. |
| Updating `lastActivity` before checking expired. | Expired sessions get resurrected. | Check expiry first; atomic touch. |
| Letting browser send `lastActivityAt`. | Clients falsify timestamps to extend access. | Server trusted clock. |
| Treating cookie `Expires` as session security. | Custom clients keep sending old cookies. | Server-side invalidation. |
| Deleting cookie without revoking state. | Stolen cookies/tokens stay usable. | Server revocation and credential handling. |
| Treating IdP logout as logging out all apps. | Local sessions/tokens survive. | Per-app session mapping/revocation. |
| App idle redirecting to SSO counts as reauth. | IdP silent SSO issues new local session. | Fresh authentication / step-up policy. |
| Treating access token `exp` as idle timeout. | Token TTL does not reflect user inactivity. | Separate token/app policies. |
| Background auto-refreshing tokens forever. | Token family outlives user idle. | Refresh inactivity/revoke/session binding. |
| Not checking absolute TTL on touch. | Session extends past policy. | `min(idleDeadline, absoluteDeadline)`. |
| Unversioned session DB updates. | Late requests resurrect after logout. | CAS/transactions/tombstones. |
| Stale Redis replicas for admin rights. | Slow revocation, out-of-policy ALLOW. | Consistency/risk-based checks. |
| WebSocket heartbeats extend human session. | Abandoned sessions never expire. | Transport vs. meaningful activity. |
| Not closing WebSockets on Leaver. | Sensitive data continues streaming. | Proactive close / per-message authz. |
| Not re-evaluating roles after Mover. | Caches retain prior department privileges. | Invalidate/refresh authz context. |
| Waiting for idle timeout on Leaver. | Residual access post-termination. | Event-driven revoke + readback. |
| Thinking SCIM `active=false` suffices. | SaaS API tokens/sessions stay usable. | Target-specific mechanisms. |
| PAM portal CLOSED proves SSH disconnected. | Privileged target session stays active. | Broker/target audit + access verification. |
| Admin sets own timeout to infinite. | Increases standing privilege. | Policy change control + SoD. |
| Applying browser timeouts to service bots. | Workloads fail or add unsafe keep-alives. | M2M identity/token/lease policies. |
| Ignoring users filling long forms. | Data loss / poor UX encourages workarounds. | Warnings, safe autosave, reauth. |
| Logging raw session cookies. | Credentials leak into SIEM. | Reference IDs + redaction. |
| Marking UNKNOWN targets as REVOKED. | False security reporting. | Reconciliation / coverage reporting. |

## 32. Scenario Exercises

### Scenario A — Polling Keeps Session Alive 24 Hours

An admin portal sets a 10-minute idle timeout, yet the SPA calls `/notifications` every 15 seconds. An employee leaves at 09:00; at day's end the API still returns data.

**Question:** Why did the timeout fail, and where should it be fixed?

**Hint:** Updating `lastActivityAt` on every request allowed polling to extend the session. Distinguish meaningful activity, enforce server-side, and enforce an absolute cap.

### Scenario B — IdP Silently Re-SSOs After Local Timeout

An app hits idle timeout, redirects via OIDC, and immediately opens a new session because the IdP cookie remains alive.

**Question:** Is this an OIDC bug? What if policy requires fresh reauthentication?

**Hint:** Not necessarily a protocol error. Define **fresh authentication** requirements, use appropriate IdP parameters (`max_age`/`auth_time` where supported), and verify rather than merely resetting the local session.

### Scenario C — Mover Retains Old Role in JWT

A Support employee transfers to Finance. A JWT access token issued pre-Mover has 30 minutes left; the API verifies only signature and role claims.

**Question:** Can they still read Support data? What must change?

**Hint:** If the resource does not check current policy, the token can still work. Address TTL, introspection/revocation, authz versioning, event invalidation, and target reconciliation.

### Scenario D — Concurrent Logout and Touch

A request received before logout writes `lastActivityAt` after logout deleted the session. The app uses upsert, recreating an ACTIVE record.

**Question:** Which concurrency principle was violated?

**Hint:** Sessions must never be resurrected. Use conditional updates/CAS, state/version/tombstones, and check expiry before touching.

### Scenario E — Leaver Has 14 Minutes of Idle Left

HRIS confirms employee termination at 10:00. The app session's last activity was 09:59 with a 15-minute idle timeout.

**Question:** Should we wait until 10:14 to block?

**Hint:** No. Leaver revocation applies independently. Block per policy across IdP, apps, tokens, PAM, and target access.

### Scenario F — PAM Closed Portal While SSH Still Runs

PAM portal hits a 5-minute idle timeout. A previously opened privileged SSH session continues executing commands.

**Question:** Can the user be marked stripped of all admin privileges?

**Hint:** No. Verify broker sessions, target SSH/sessions, active JIT grants, tokens, and direct permissions.

### Scenario G — Offline App Replays Queued Command

A traveling employee queues an export request offline; meanwhile, their role is revoked. When connectivity returns, the mobile app syncs the old command.

**Question:** How should the backend handle it?

**Hint:** Check authentication and authorization **at server receipt/execution time**, never accepting merely because the action was queued while authorized.

### Scenario H — Service Account "Logged Out" After 15 Minutes

A bot running every 2 hours uses a service principal, gets subjected to a web-browser human idle timeout, and repeatedly fails. Ops adds a 30-second ping to keep the session alive forever.

**Question:** What is the proper alternative design?

**Hint:** Separate machine identities from human sessions; use token TTLs, workload owners/leases, key rotation, scopes, and lifecycle revocation instead of ping bypasses.

### Scenario I — Cookie Expiry Desynced from Backend

The browser deletes the cookie after 30 minutes. Yet a stolen session ID remains accepted by the API for 8 hours because the server lacks idle timeout.

**Question:** Is the system properly protected?

**Hint:** No. Browser cookie expiry is only a helper; the server must validate idle/absolute/revocation state.

### Scenario J — Continue Button Extends Admin Access Infinitely

The IAM portal lets users click "Continue session" every 9 minutes, endlessly granting 10 more minutes with no absolute cap or step-up.

**Question:** Which limits are missing?

**Hint:** Absolute lifetime, activity legitimacy, CSRF/rate limits, privilege-specific step-up/PAM TTLs, and policy change control.

## 33. Idle Timeout Implementation Checklist in IAM

1. Have you identified which **application/session types** need human idle timeouts?
2. Are idle timeouts distinguished from absolute lifetimes, token TTLs, refresh inactivity, and PAM JIT TTLs?
3. Does every session record `createdAt`, `lastMeaningfulActivityAt`, status, and policy reference?
4. Is trusted server time used with clear boundary expiration rules?
5. Is `min(idleDeadline, absoluteDeadline)` enforced?
6. Are sessions blocked if `REVOKED` or the subject lifecycle is no longer eligible?
7. Does the backend check expiry **before** extending activity?
8. Do only policy-designated meaningful events extend the timer?
9. Are notification polling, auto token refresh, and WebSocket pings excluded from human activity?
10. Are clients prevented from spoofing activity/presence to extend access indefinitely?
11. Do extension endpoints enforce authentication, authorization, CSRF, and rate limits?
12. Do session IDs have sufficient entropy, `Secure`/`HttpOnly` cookies, and fixation defenses?
13. Is cookie expiry distinguished from server-side invalidation?
14. Is an independent absolute lifetime enforced despite continuous requests?
15. Is there a reauthentication/step-up policy for sensitive data after idle time or privilege elevation?
16. When local sessions expire while IdP SSO stays active, does the app enforce fresh-auth requirements?
17. Are IdP sessions, RP/SP sessions, and resource-server authorizations distinguished?
18. Are coverage limits of OIDC/SAML logout integrations clearly understood?
19. Are unexpired JWT access tokens post-idle/logout controlled per risk?
20. Do refresh tokens enforce rotation/reuse detection/inactivity/absolute rules as needed?
21. Is silent refresh blocked from recreating sessions against policy?
22. Do browser SPAs provide warnings and safe draft handling before timeout?
23. After 401, does the frontend avoid auto-replaying sensitive actions or looping refreshes?
24. Do distributed session stores use atomic/CAS/versioned updates to stop resurrection?
25. Can revoked sessions never be updated by late requests?
26. Does cache/session replication consistency fit the risk tier?
27. Do WebSocket/streaming channels revalidate and proactively close when needed?
28. Are mobile offline commands re-authorized server-side on sync?
29. Are non-ACTIVE Joiners prevented from using sessions to bypass start dates?
30. Do Movers invalidate or refresh stale roles/cached authorizations?
31. Do Leavers proactively revoke sessions/tokens/privileges rather than waiting for idle?
32. Are stale Mover/Leaver events blocked from restoring sessions?
33. When SCIM disables accounts, are target sessions/tokens verified rather than assumed dead?
34. Are PAM/JIT broker/target sessions and privilege TTLs tracked independently?
35. Is SoD enforced on editing session timeout policies and approving exceptions?
36. Do service/workload identities use dedicated token/credential lifecycles rather than human timeouts?
37. Are session creation, meaningful expiry, logout, security/JML revokes, and failures audited?
38. Are raw cookies, session IDs, access/refresh tokens, and private keys omitted from logs?
39. Is revocation propagation latency measured up to target effective denial?
40. Do dashboards report UNKNOWN coverage when SaaS sessions/tokens cannot be observed?
41. Do unit/integration tests check before/at/after deadlines down to the millisecond?
42. Are background browser tabs, polling, refreshes, and SSE/WebSocket heartbeats tested?
43. Are multi-node behavior, concurrent logouts, stale caches, and store outages tested?
44. Are IdP silent SSO re-login and step-up freshness tested?
45. Are old permissions checked after Mover, Leaver, device loss, and privileged revocation?
46. Are unexpired access tokens with revoked sessions tested?
47. Are sessions/credentials of secondary accounts and local accounts checked?
48. Do exceptions have risk owners, expiry dates, and compensating controls?
49. Can you prove **sessions expired on the control plane and actions are DENIED at targets**?
50. Does idle timeout reduce residual access **without breaking machine services or creating risky UX workarounds**?

## Conclusion

**Idle timeout** bounds how long an **interactive session** stays usable without meaningful activity. To provide real protection, applications must define **meaningful activity** accurately, enforce **server-side trusted time**, combine with **absolute lifetime**, reject expired sessions before touching them, and handle concurrency/revocation so late requests cannot resurrect sessions. Cookie expiry, JavaScript countdowns, OAuth token `exp`, and SSO logins are distinct clocks and mechanisms that do not replace idle timeout.

In the **Identity Lifecycle**, access sessions must obey **Joiner–Mover–Leaver**: Joiners receive access only when eligible, Movers must re-evaluate cached permissions, and Leavers require **proactive revocation** across IdPs, apps, tokens, and targets based on risk—never simply waiting for idle deadlines. **SCIM/connectors** assist provisioning within their scope; **RBAC/ABAC/PAM** continue governing permissions and privileges; **service/workload identities** require token/credential lifecycles suited to machine operations rather than human inactivity timers.

A trustworthy **Session Management** program monitors both **control-plane session state** and **effective permissions at resources**, measures time from revocation to DENY, reports UNKNOWN when evidence is missing, and remediates lingering sessions/tokens. Doing so bounds abandoned sessions, maintains smooth operations, and reduces **residual access** when identities or roles change.
