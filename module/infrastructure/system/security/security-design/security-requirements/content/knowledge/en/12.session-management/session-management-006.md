# Idle timeout

## 1. What security requirement is idle timeout?

Idle timeout is the time limit a session is permitted to go without **policy-valid activity** before it can no longer be used to access protected resources. The goal is typically to reduce the window during which an unattended session can be exploited, such as when a user steps away from a machine without logging out.

A requirement saying “auto-logout after 15 minutes of inactivity” lacks critical details: which activities count, where the system observes them, which clock decides, whether tabs share a session, and whether already-issued tokens remain usable after timeout.

A complete specification must describe behavior at access checkpoints rather than only describing the UI switching to a login screen. A user or another program can still send requests directly even after a web page hides its content.

Idle timeout also does not prove the current user is still the original authenticated user. If an attacker already holds the session and continuously generates accepted activity, the session may never be considered idle. Therefore, idle timeout must be paired with absolute session lifetime, session revocation, and re-authentication requirements where appropriate.

## 2. Distinguishing time limits

| Mechanism | Starting or updated baseline | Question addressed |
|---|---|---|
| Idle timeout | Most recent valid activity of the session | Has the session sat unused for too long? |
| Absolute timeout | Start of session lifecycle per policy | Has this session existed for too long, even with activity? |
| Access token lifetime | Issuance time and expiry of the token | Is this specific token still within its accepted lifetime? |
| Refresh token lifetime | Lifecycle and usage rules for renewal credentials | Can a new token be issued from this refresh credential? |
| Authentication freshness | Timestamp and assurance level of relevant authentication | Is re-authentication needed before a sensitive operation? |
| Cookie storage duration | Browser cookie storage and sending rules | Does the browser still retain or send session information? |

These limits can have different values and do not substitute for one another. An existing cookie does not mean a session is valid; an unexpired access token also does not prove the session has not exceeded its idle timeout.

With a simple model, define:

```text
idleDeadline     = lastQualifyingActivityAt + idleTimeout
absoluteDeadline = sessionStartedAt + absoluteTimeout
effectiveDeadline = min(idleDeadline, absoluteDeadline)
```

A session remains usable at evaluation time when it has not been revoked, has not violated other security conditions, and `serverNow < effectiveDeadline`. If policy chooses expiration right at the boundary, `serverNow >= effectiveDeadline` must be rejected. Boundary rules must be consistent across components to avoid one place treating exactly 15 minutes as valid while another treats it as expired.

Accepted activity can update the idle deadline, yet must not silently extend the absolute deadline. Issuing a new access token is also not necessarily starting a new session.

## 3. Defining valid activity

### 3.1. Activity the system actually observes

The server typically observes requests, connection messages, or events sent by the application. It does not directly know whether a user is sitting before the screen reading a document or simply left background code running.

Therefore, specify precisely in terms of verifiable events—for example, “authenticated, authorized business request on the activity-qualifying allowlist”. Do not claim the server guarantees human presence detection if the implementation relies solely on network traffic.

| Event | Should it auto-renew the session? | Details to clarify |
|---|---|---|
| User submits an allowed business request | May count | List of operation types and recording timestamp |
| User opens a page containing protected data | May count | Does the request actually reach the server or only read from cache? |
| Notification polling every 30 seconds | Typically should not count by default | If counted, an open background page can keep the session alive indefinitely under idle policy |
| Connection heartbeat or ping | Does not prove an active user | Separate connection keep-alive from session renewal |
| Automatic token refresh | Should not count as user activity by default | Refresh must check session state and idle rules independently |
| Request rejected by authentication or authorization | Should not renew by default | Prevent invalid traffic from keeping a session alive |
| Mouse movement or keystrokes in frontend | May serve as a supporting signal | Client data can be spoofed; requires server-side bounds and checks |
| Server-side background job | Typically not user session activity | Separate job lifecycle from interactive session |

Policies can differ across products. What is mandatory is that qualifying event types are clearly documented and share the same meaning across frontend, gateway, and backend.

### 3.2. Do not trust client-asserted timestamps

Clients must not set `lastActivityAt` in the future or send a recent timestamp to revive an expired session. The server decides when activity is accepted based on authoritative time sources and session state.

A header like `X-User-Active: true` is merely client-supplied data. It does not prove human action and must not bypass authentication, authorization, or request-origin checks. Likewise, a session-extension endpoint must not become a way for background or spoofed requests to keep a session alive without meeting policy.

Reading content for a long time without sending requests is another scenario requiring a decision. If a product wants to let users actively keep a session alive, it can provide a warning and explicit continue action. Requirements must still acknowledge this is a client-sent event, not absolute proof of legitimate user presence.

## 4. Server must hold expiration authority

### 4.1. State and processing order

A session model may store session ID, identity, start time, most recent valid activity, state version, revocation flag, and authentication assurance level. Not every system needs these exact fields, yet equivalent data is needed to enforce committed limits.

A conceptual processing sequence is:

```text
1. Verify session credential and read authoritative state.
2. Obtain server-side evaluation timestamp.
3. Check revocation, idle deadline, and absolute deadline.
4. If expired, reject; do not update activity to restore the session.
5. Evaluate access permissions and classify whether the request counts as activity.
6. For qualifying activity, update activity timestamp with concurrency control.
7. Permit processing per the operation's authorization rules.
```

This is an illustrative sequence, not ready-made code for every framework. Session checking and updating must coordinate tightly enough to avoid creating a window where a request using stale data extends an expired or revoked session.

Expired-data cleanup jobs are not policy enforcement points. Even if a session record has not been physically deleted, requests must still be rejected once past the deadline. Conversely, a data-store TTL must not accidentally delete a still-valid session early if activity writes are improperly optimized.

### 4.2. Contention between requests

Two requests may read the same old activity timestamp, or one request may arrive just as another revokes the session. Effective ordering must be ensured via appropriate mechanisms such as conditional updates, transactions, or atomic operations in the session store.

If the state version changes during processing, do not overwrite the newer result with the older copy. In particular, writing an activity timestamp must never clear a revocation flag or restore active state from a prior read.

Do not use the time a request began on one machine as justification to extend a session indefinitely later. If a request waits in a queue and the session has expired by evaluation time, policy must state how it is handled. A client sending a request before the deadline does not prove the server admitted it before the deadline.

### 4.3. Time in multi-node systems

Nodes must share the same deadline calculation and clock-skew assumptions. Clock regression, node restarts, or lagging state replicas can cause machines to reach different conclusions.

One cannot rely solely on a local monotonic clock and assume its values are meaningful across nodes or restarts. Designs require time sources and persistent state storage suited to the architecture, alongside acceptable skew bounds. When clock anomalies are detected, a session confirmed expired or revoked must not become valid again because a clock shifted backward.

If reading caches or lagging replicas is permitted, factor that latency into enforcement limits. Do not claim exact timeout enforcement if a node is allowed to rely on stale state for several minutes.

## 5. Timeline example

Suppose a hypothetical system chooses a 15-minute idle timeout and an 8-hour absolute timeout. These numbers illustrate how to specify, not universal defaults for every application.

| Time | Event | Outcome under illustrative policy |
|---|---|---|
| 09:00 | Login, session created | Initial activity timestamp is 09:00, absolute deadline is 17:00 |
| 09:10 | Valid business request submitted | Idle deadline moves to 09:25 |
| 09:20 | Automatic notification polling | Does not change activity timestamp because polling is excluded from policy |
| 09:24:59 | Only reading already-loaded page, no new valid request | No server-side activity update |
| 09:25 | Business request reaches session evaluation point | Rejected if expiration rule is `now >= deadline` |
| 09:26 | Client sends request to continue old session | Cannot revive expired session merely through an extension operation |

If another valid request is accepted at 09:24, the idle deadline can move to 09:39. However, even if activity continues all day, the original session must still not exceed the 17:00 absolute deadline unless policy defines a suitable post-authentication process to create a new session.

Lock down whether activity timestamps update when a request is accepted, completed, or at another specific point. For long-running requests, these choices produce different behaviors and must appear in acceptance scenarios.

## 6. Tokens, renewal, and federated login

### 6.1. Access tokens can outlive sessions

A self-contained access token may be verified by a target service solely via signature and token expiry. If the service does not check session state, the token can still be accepted after the session passes idle timeout.

To meet real limits, the architecture needs an appropriate mechanism, such as checking session state at enforcement points, using checked version or revocation metadata, or selecting token lifetimes and delay bounds compatible with requirements. Each option has distinct costs and limits.

Changing state in the session store does not constitute proof that all tokens have ceased to be valid. Evidence must come from the points accepting requests, across all services required to be protected.

### 6.2. Renewal must not bypass idle timeout

If an application refreshes tokens automatically every few minutes and every refresh counts as activity, a background tab can keep the session active indefinitely. The effective policy then diverges from “inactive users time out”.

Refresh endpoints must check conditions applicable to the associated session, not only whether the refresh token is unexpired. A session past its idle deadline must not be revived using the same renewal credential if policy requires fresh authentication.

Clients without user interaction, such as a long-running machine job, should have appropriate credential types and lifecycles. Do not pretend they have user activity to evade interactive session idle policies.

### 6.3. Application sessions and identity provider sessions

The application session and the identity provider session may have different lifetimes. After the application session expires, a federated login flow can issue a new application session without prompting the user for credentials if the provider’s session still satisfies its own policy.

The specification must decide whether this behavior is allowed. If the goal is requiring the user to re-prove presence or fresh assurance after inactivity, ending only the application session may be insufficient. Specify re-authentication conditions and required freshness rather than assuming a redirect through a login endpoint always means the user re-authenticated.

Not every idle timeout mandates re-entering a password. Requirements depend on risk level and authentication policy; what must be verified is that the conditions for creating a new session were met.

## 7. Multiple tabs, devices, and long-lived connections

### 7.1. Scope of activity

If multiple tabs share one cookie session, valid activity in one tab typically affects the shared idle deadline. A tab displaying a stale warning may not know another tab just extended the session. The frontend should fetch authoritative status from the server rather than relying on its own timer to conclude the session has expired.

Different devices generally need separate sessions. Activity on a phone should not automatically keep a session on a public computer alive if policy specifies per-session or per-device idle limits. If a system chooses global per-identity idle tracking, state that consequence and rationale explicitly.

Cross-tab notifications help update UI state, yet are only a supporting mechanism. A tab missing notifications, being suspended by the browser, or losing network connectivity must not alter the server’s expiration conclusion.

### 7.2. WebSockets, streaming, and long-running tasks

An open connection does not mean the user is still active. Pings, pongs, heartbeats, server-pushed data, and long downloads must be clearly categorized. If business messages on the connection count as activity, the server must evaluate session state and permissions for that message type per requirements.

The specification must decide whether on session expiry the connection closes, stops sending protected data, or rejects new operations. Checking the session only at connection open may fail to stop access after idle timeout.

For a task already admitted before the deadline, distinguish session lifetime from task lifecycle. Report export might be permitted to finish while permitting download only after fresh authentication; a sensitive operation might require rechecking right before committing changes. Do not mandate aborting all work by default without assessing business impact and consistency.

## 8. Warning UI and preserving work

The UI can warn before expiration and offer a continue action. Timers serve user experience only; the server still decides whether the session remains valid and can be extended.

For example, the hypothetical system warns 2 minutes ahead. When the user clicks continue, the server checks the session at processing time. If it expired while the request was in transit or queued, the server requires authentication per policy instead of trusting that the button was clicked earlier.

UX requirements should specify:

- Warnings must be accessible via keyboard and appropriate assistive technology.
- The UI needs to refresh when a tab resumes after suspension or device wake.
- Do not show success for an operation saved only client-side when the server rejected it due to expiry.
- Already-loaded sensitive data must follow display and storage policies upon expiry.
- Draft-preservation mechanisms must not store secrets or sensitive data in unsuitable locations solely to prevent lost content.
- After re-authentication, resubmitting data-modifying operations requires appropriate confirmation and anti-duplication controls.

Session expiry cannot retract data the user already downloaded or copied earlier. Data protection requirements must distinguish halting new access from erasing data that already left the system.

## 9. Writing verifiable requirements

Values in the table below belong to a hypothetical application and must be adjusted according to real risk, users, device types, and architecture.

| ID | Sample requirement | Intended verification method |
|---|---|---|
| IT-01 | Interactive sessions must be rejected at access checkpoints when no valid activity occurs for 15 minutes; exact boundary timestamps count as expired. | Send requests immediately before, at, and after the limit using controllable time. |
| IT-02 | Only allowlisted, authenticated, and authorized business requests update activity; polling, heartbeats, and auto-refreshes must not count. | Emit each request type and compare server activity timestamps and deadlines. |
| IT-03 | Clients must not dictate activity timestamps or alter deadlines; self-declared time fields must not extend sessions. | Modify client clock and send future timestamps or spoofed extension requests. |
| IT-04 | Expired or revoked sessions must not become valid again via activity-update requests, refresh tokens, or stale cache entries. | Race revocation against renewal, then replay old requests or tokens. |
| IT-05 | The 8-hour absolute timeout must hold even if the idle deadline is updated repeatedly. | Generate continuous activity and send requests at the absolute deadline. |
| IT-06 | For enforcement points using caches, session expiry or revocation must apply within the published 5-second maximum delay; direct-check components must enforce the deadline at evaluation time. | Send requests across multiple nodes, including cached nodes, within the window after deadline or revocation. |
| IT-07 | Activity on one device must not extend another device’s session; multiple tabs sharing one session must share the same idle deadline. | Create two sessions on two devices and multiple tabs within one session to compare behavior. |
| IT-08 | UI must warn 2 minutes ahead when state is observable, but continue requests succeed only if the server confirms the session is still valid. | Suspend tabs, switch tabs, delay network, and click continue right near expiry. |
| IT-09 | Refresh paths and long-lived connections must check session conditions per policy; unexpired tokens must not bypass idle timeout at in-scope enforcement points. | Hold connections or refresh in the background then attempt actions after idle deadline. |
| IT-10 | When the session store is unavailable, protected admin actions must be rejected or return a temporary error per contract; never allow by default due to unreadable state. | Disconnect the session store and send administrative actions through each access path. |
| IT-11 | Timeout configuration changes must have versioning, an actor, and rules for existing sessions; shortening timeouts must not lose track of sessions needing expiry. | Reduce timeout in a multi-node system and verify outcomes for existing sessions. |

IT-01 defines the policy deadline; IT-06 discloses a propagation window on cached components. If risk requires immediate rejection at the deadline everywhere, the architecture must eliminate that window or provide a checking mechanism meeting the requirement. Do not report “exact 15 minutes” system-wide if an additional acceptance window actually exists.

Terms like “before deadline” and “after deadline” must refer to the defined evaluation timestamp. Verification must account for clock skew and measurement precision rather than drawing conclusions solely from a browser clock display.

## 10. Key acceptance scenarios

The scenarios below are inputs for later implementation and verification, not already-executed test results.

**Background polling only:** User opens a page and leaves, while the app keeps calling a notification API. The session must expire per policy if polling is excluded from valid activity.

**Request arriving right on boundary:** Last activity timestamp is 10:00 and idle timeout is 15 minutes. When the checkpoint uses evaluation time 10:15:00, the request must be rejected if policy chooses `>=`; a new activity timestamp must not be written before checking.

**Two tabs with differing info:** Tab A just performed valid activity while Tab B displays a warning from stale data. Tab B must sync back to server state instead of closing a still-valid session or renewing with stale state.

**Refresh right after expiry:** Refresh token is still unexpired, yet its associated session exceeded idle timeout. The endpoint must not issue a new token to continue the old session if policy requires fresh authentication.

**Concurrent revocation and activity update:** An administrator revokes a session while a business request updates activity. No execution ordering may let the update overwrite the revocation flag and restore the session.

**Node with lagging cache:** One node learns the session expired while another holds a cached entry. Requests on the lagging node must obey the published maximum window; exceeding the window fails the requirement.

**Suspended tab or device:** Device sleeps for 30 minutes while JavaScript timers pause. On wake, server-side state still decides; unelapsed client timers must not preserve privileges.

**Request spanning across deadline:** A task starts while the session is valid and finishes after the deadline. Behavior must match the chosen rule: task allowed to complete, re-checked before sensitive changes, or requiring fresh authentication to retrieve results.

**Client or server clock changes:** Changing the client clock must not extend sessions. Server clock anomalies must be detected and handled by design; an already-expired session must not revive when clocks step back.

**Federated login creating a new session:** After application timeout, the login flow may still find an active identity provider session. The system must verify conditions for creating a new session and fresh authentication per policy rather than seeing a successful redirect and assuming compliance.

## 11. Operational observability and optimization

Logging expiration events should distinguish idle timeout, absolute timeout, revocation, session-store errors, and authentication failures. One may log a correlation ID or safe session ID representation, scoped identity, timestamp, policy version, and enforcement point. Never log session cookies, bearer tokens, or refresh secrets.

Useful metrics include expired session counts by cause, post-timeout rejected request rates, state-propagation latency, refresh errors due to session expiry, and session-store read errors. Frontend metrics do not substitute for server enforcement data.

Writing activity timestamps on every request can be resource-intensive. If optimizing via batched updates, state the impact explicitly: stale stored timestamps can expire sessions early; arbitrarily extended TTLs or stale caches can keep sessions alive longer than intended. All errors must be bounded and stay within an accepted contract, never hidden behind “roughly 15-minute timeout”.

When changing policies, decide whether changes apply immediately to existing sessions or only to new sessions. For example, lowering timeout from 30 to 15 minutes may require some sessions to expire immediately. Nodes must share the same policy version or follow a controlled rollout; changing a setting on a single gateway does not prove all services adopted it.

## 12. Common specification mistakes

| Specification or implementation approach | Problem | What to clarify |
|---|---|---|
| Only place timers and redirects in frontend | Direct requests can still be accepted | Check deadline server-side at resource protection points |
| Every request counts as activity | Polling and background refreshes keep sessions alive forever | List of valid events and update rules |
| Extend first, check expiration second | Late requests can revive sessions | Evaluation order and concurrency-controlled updates |
| Equate cookie expiry with session expiry | Client and server state can diverge | Separate cookie storage, session state, and tokens |
| Allow refresh as long as token is unexpired | Bypasses session inactivity limits | Check session conditions on the refresh path |
| Check only when opening long-lived connections | Data remains accessible past timeout | Continuous checks and how connections close or restrict |
| Scheduled session cleanup job is enough | Requests can use sessions between cleanup runs | Reject by deadline even before the record is deleted |
| Fail to specify tab or device scope | Activity elsewhere extends sessions unintentionally | Idle counting unit: session, device, or identity |

A verifiable idle timeout requirement must specify qualifying activity, the authoritative state source, boundary rules, session scope, and enforcement limits. These details determine whether a session actually stops granting access or merely disappears from the UI.
