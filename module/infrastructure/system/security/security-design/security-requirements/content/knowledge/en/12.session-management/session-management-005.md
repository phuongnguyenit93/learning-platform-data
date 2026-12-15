# Session timeout

## 1. Session timeout is an access control requirement

**Session timeout** is the rule terminating a session’s validity after a specified duration or at a specified point in time. Once a session is no longer valid, the credential representing it must not continue permitting access to resources requiring authentication per published policy.

For example, a learning platform operator opens the admin page on a shared machine and walks away. If the session remains usable for hours afterward, another person can continue operating under the operator’s identity. Idle timeout limits the duration of inactivity during which a session remains accepted. Absolute lifetime limits the entire session lifecycle, even with continuous activity.

A phrase like “auto-logout after 15 minutes” is insufficient for implementation and verification. One must specify where the 15 minutes counts from, which activities reset the counter, where the server enforces it, and how existing tokens or connections are handled.

In a security requirements specification, timeout must be an effective decision at the point protecting resources. A countdown timer in the UI only helps the user understand status; it is not the authority deciding whether the session still holds access rights.

## 2. Timeout types to distinguish

| Concept | Calculation baseline | Objective |
|---|---|---|
| Idle timeout | Most recent policy-valid activity | Limit abandoned or unused sessions |
| Absolute timeout | Start of session lifecycle | Limit maximum lifetime, even with continuous activity |
| Token lifetime | Expiration time of a specific credential | Limit how long a single token is accepted |
| Re-authentication requirement | Authentication event meeting required assurance | Ensure sensitive operations have sufficiently fresh authentication |
| Cookie expiry | Time browser stops storing or sending cookie per config | Client-side credential management |

These milestones are related but do not substitute for one another. An existing cookie does not make an expired session valid. A deleted cookie also does not prove the server invalidated the session or previously copied credentials.

Similarly, an unexpired access token does not necessarily mean the user’s session still meets idle timeout. If the system still accepts the token after the session should have expired, treat this as a design limitation to resolve or explicitly document as a different policy.

### 2.1. Idle timeout

Idle timeout is commonly expressed by duration `I`. If `lastActivityAt` is the timestamp of the last valid activity, the idle deadline is:

```text
idleDeadline = lastActivityAt + I
```

Not every packet is a qualifying activity to refresh this timestamp. Background polling, WebSocket heartbeats, or scripts running in an abandoned tab can keep sending data even when no user is present.

### 2.2. Absolute timeout

If a session is created at `createdAt` and the maximum lifetime is `A`, the absolute deadline is:

```text
absoluteDeadline = createdAt + A
```

Valid activity can push `idleDeadline` forward, but must not alter `absoluteDeadline`, unless policy permits starting a new session lifecycle after a controlled new authentication event. Issuing a new token automatically is not evidence of that new authentication event.

### 2.3. Sufficiently fresh authentication for sensitive operations

A session may remain valid for reading learning progress while being unqualified to change MFA methods or grant administrative privileges. A re-authentication requirement can rely on `lastStrongAuthenticationAt`, separate from `lastActivityAt`.

A user simply opening a page does not make a strong authentication event fresher. Therefore, do not share one timestamp field for both session activity and authentication freshness.

## 3. Timing model and expiration conditions

With both idle and absolute limits, the effective expiration timestamp of the session is:

```text
effectiveDeadline = min(idleDeadline, absoluteDeadline)
```

A clear boundary rule can be:

```text
sessionExpired = now >= effectiveDeadline
```

Under this rule, a request evaluated right at the expiration boundary is no longer accepted under that session. Do not let each service pick different comparison operators independently.

Example with a 15-minute idle timeout and an 8-hour absolute timeout:

```text
08:00  Session created                    absoluteDeadline = 16:00
08:10  Valid activity                     idleDeadline     = 08:25
08:24  Background polling                 idleDeadline     = 08:25, unchanged
08:25  Request requiring authentication   Session has expired

15:50  Valid activity in a continuous session from 08:00
       idleDeadline                       = 16:05
       effectiveDeadline                  = 16:00
16:00  Session expires absolutely even while actively in use
```

The two timelines illustrate two distinct scenarios; the session that expired at 08:25 does not automatically revive to continue until 15:50. To reach the end-of-day continuous-activity branch, sufficient valid activity must occur before each idle deadline is reached.

The 15-minute and 8-hour values are illustrative design examples in this article, not limits applicable to every application. Choosing deadlines requires considering data, user privileges, device types, hijack impact, and workflow needs.

## 4. Defining which activities count

A requirement that “every request refreshes the session” easily turns idle timeout into a limit that is almost never reached. An open tab can send automated requests continuously even after the user has walked away.

Activities must be classified deliberately:

| Activity | Illustrative policy | Rationale |
|---|---|---|
| User navigates to an authenticated business page | May refresh idle timer | Operation within accepted usage flow |
| User submits a valid form | May refresh idle timer | Business activity within session scope |
| Background notification polling | Does not refresh | Does not prove the session is being used by a user |
| WebSocket ping/pong | Does not refresh | Only proves connection liveness |
| Automatic access token renewal | Does not refresh | Technical activity, not a counted interaction |
| Request using an expired session | Does not refresh | Must not allow expired credentials to restore validity |
| Loading public assets or UI files | Does not refresh | Does not reflect business activity requiring a session |

The server must decide based on operation type and managed policy. Do not trust a field like `userActive=true` or an activity timestamp sent by the client to extend a session unconditionally.

Even counted requests cannot conclusively prove a human sits before the screen. Someone who hijacked the credential can keep generating valid activity. This is why idle timeout must work alongside absolute timeout, credential protection, and anomalous behavior detection.

Features such as auto-saving coursework require separate decisions. If auto-save counts as activity, an abandoned page can sustain the session. If it does not count, the application must provide warnings and protect the user’s work when the session nears expiry. This behavior must not be an accidental side effect of middleware updating timestamps on every request.

## 5. Server-side enforcement and state management

### 5.1. The client is not a trusted time source

Users can alter JavaScript, device clocks, local storage, or requests sent to the server. Such changes must not extend session validity.

The UI may receive `expiresAt` from the server to display warnings. When a machine sleeps or a tab is throttled by the browser, timers may slow down or pause. Upon resuming activity, the application must confirm session status with the server before performing protected actions.

### 5.2. Check before refreshing the timestamp

Processing order carries security significance. If the server updates `lastActivityAt` as soon as it receives a request and only checks expiration afterward, an expired session may get refreshed before detection.

The following pseudocode illustrates the idea for a centralized session store, not production-ready implementation code:

```text
authorizeSession(sessionId, request):
    atomically for the current session version:
        session = load(sessionId)
        now = authoritativeTime()

        if session does not exist or session.state != ACTIVE:
            return DENY

        deadline = min(
            session.lastActivityAt + session.idleLimit,
            session.createdAt + session.absoluteLimit
        )

        if now >= deadline:
            transition session to EXPIRED
            return DENY

        if request is eligible to renew idle time:
            session.lastActivityAt = now
            save only if the session is still ACTIVE
            and the session version has not changed

        return ALLOW_FOR_THIS_AUTHORIZATION_CHECK
```

The permission decision here applies to the current check, not authorization to perform all future actions. Authorization for specific actions and resources must still be enforced per business policy.

### 5.3. Concurrent requests and terminal states

Two closely timed requests may read the same session record. One request may also be refreshing the timestamp while another executes logout or session revocation. The design must ensure a late update cannot move a session from `REVOKED` or `EXPIRED` back to `ACTIVE`.

Atomic operations, version checks, conditional updates, or equivalent store mechanisms may be required. The essential requirement is the invariant: **activity from an old credential must not restore a terminated session**.

Do not overwrite the timestamp with an older value merely because that request finished later. Using the completion time of a long-running task for renewal should also be avoided if policy defines activity at the time the request is evaluated for admission.

## 6. Distributed systems, caching, and accuracy

In a multi-node architecture, the same session may be handled across multiple instances or services. If each keeps a separate `lastActivityAt` without synchronization rules, a session may expire on one node while remaining active on another.

Requirements must specify the time source, session state source, and enforcement points. Server clocks must be managed; do not use user-side clocks to determine validity. Monotonic clocks can assist in measuring intervals within a single process, yet do not solve comparing times across multiple machines or across restarts.

Caching also introduces latency. A node may retain a “session valid” record after the authoritative source marks it expired or revoked. If policy tolerates an enforcement delay, state the limit alongside the accepted risk. If exact expiration at the published milestone is required, the architecture must not silently add extra time due to caching or periodic checks.

Example requirement:

> **ST-DIST-01:** Every point accepting credentials of an administrative session must enforce the same idle and absolute timeout rules. No point may accept requests at or after `effectiveDeadline` merely because the session record remains in cache or has not yet been processed by a cleanup job.

Expired-record cleanup jobs primarily serve data and resource management. Security must not depend on whether that job has run: a record still sitting in the database past its deadline must be rejected.

When the session store is unavailable, the system must follow a specified failure behavior. For resources requiring a valid session, do not permit bypass simply because verification failed. Public functionality or a dedicated recovery path may be allowed if clearly designed into policy.

## 7. Access tokens, refresh tokens, and SSO

### 7.1. Token expiry does not equal session expiry

A session may span multiple consecutive access tokens. A refresh token can issue a new token without a new user authentication interaction. Therefore, specify whether refresh is blocked when the session has exceeded its idle or absolute timeout.

> **ST-TOKEN-01:** Issuing or renewing credentials must not alter the session lifecycle origin timestamp and must not refresh the idle timer without policy-accepted activity. Once a session expires, the system must prevent issuing new credentials tied to that session.

Blocking refresh is insufficient if old access tokens are still accepted by APIs. The design must specify how enforcement points learn that a session has lost validity, such as checking session state or using an appropriate centralized verification mechanism.

With fully independently verified self-contained tokens, token claims do not automatically change when `lastActivityAt` changes elsewhere. Short token lifetimes limit the exposure window, yet do not independently produce exact idle timeouts for the overall session. Requirements must match what the architecture can actually enforce.

### 7.2. Application sessions and identity provider sessions

In SSO, the application session and the identity provider session can have separate lifetimes. When the application session expires, redirecting to the identity provider may return the user without credential entry because the SSO session remains active.

If the goal is solely ending the local session lifecycle, that behavior may align with policy. If the goal is requiring user presence and re-authentication, specify freshness and authentication-method conditions, and verify corresponding evidence from the provider. Do not assume a redirect automatically equals a fresh authentication.

### 7.3. Remember me and trusted devices

Remember-me features can use longer-lived credentials to create new sessions. They must not silently disable administrative session limits or re-authentication requirements for sensitive operations.

Separate remembering an identifier, remembering a device, and auto-login. Each feature has different impacts. For example, a browser remembering an account name does not mean an authenticated session should stay open indefinitely.

## 8. Multiple tabs and long-lived connections

### 8.1. Multiple tabs sharing a session

Tabs in the same browser typically share session cookies. If policy applies per session, valid activity in tab A can refresh the idle timer for the session tab B is using.

Do not describe “each tab expires independently after 15 minutes” if credentials and actual state are shared. If per-task or per-window isolation is needed, design a separate mechanism rather than placing JavaScript timers in each tab.

The UI should synchronize expiration or re-login signals across tabs when possible, yet the final decision remains on the server. A tab that missed a notification must still be rejected when using an expired credential.

### 8.2. WebSockets and streaming

Checking a session at connection handshake does not guarantee the connection remains valid hours later. Specify how expiration is detected when no new HTTP requests arrive.

For long-lived connections, requirements may include checking before each privileged operation, stopping protected data after the deadline, and closing the connection per published limits. Ping/pong must not automatically refresh the idle timer if it only maintains connection liveness.

If the server keeps pushing sensitive data after session expiry because no new message arrived from the client, the timeout policy is not fully enforced. Timers, state-change notifications, or periodic checks must align with the latency permitted by requirements.

### 8.3. In-flight tasks

An operation accepted before expiration may still be running past the expiration timestamp. Distinguish permission to submit new operations from handling already-accepted tasks.

For example, a long-running data export might require rechecking permissions before issuing the download link. Aborting in-flight transactions or stopping mid-upload must be specified per business rules; do not assume session closure automatically rolls back all side effects that occurred.

## 9. Warnings, re-authentication, and unsaved data

A good experience informs users that a session is about to expire without weakening server-side rules. For example, the application may show a warning 2 minutes before the idle deadline based on server-provided info.

A “Continue session” button must trigger an interaction verified by the server while the session is still valid. If the session has already expired, require login or re-authentication per policy. Do not let this button revive an old credential merely because the warning is still on screen.

If a user is taking a test or composing long content, specify how drafts are saved before expiry and recovered after re-authentication. Sensitive data should not be stored in persistent client-side storage solely to avoid losing work without appropriate protection policies.

After expiration, the application must not automatically re-submit a state-changing request merely because the user just logged back in. Ensure the current principal, intent, and business conditions still match; repeatable operations need appropriate deduplication controls.

Already-rendered pages may remain in browser memory or history. Timeout controls granting continued access, not erasing all data already delivered to the client. Cache policies and UI masking after expiry can limit data exposure, yet should not be described as absolute revocation of every copy.

## 10. Measurable security requirement examples

Suppose a learning platform admin portal applies a 15-minute idle timeout, an 8-hour absolute timeout, and requires strong authentication within the last 5 minutes before changing MFA methods. These values are examples for a specific risk profile.

| ID | Requirement | Intended verification method |
|---|---|---|
| ST-IDLE-01 | Server rejects session-requiring requests when elapsed time since last counted activity reaches or exceeds 15 minutes | Send requests right before, at, and after deadline using a controllable time source |
| ST-ABS-01 | Server rejects credentials of a session lifecycle at or after 8 hours from creation, even with continuous activity | Maintain valid activity and test requests at the absolute deadline |
| ST-ACT-01 | The list of activities refreshing the idle timer is centrally configured and managed; polling, heartbeats, and refresh tokens are excluded in this example | Compare `lastActivityAt` before and after each interaction type |
| ST-ORDER-01 | An expired request must not update activity and thereby become valid | Send first request after idle deadline and verify status |
| ST-END-01 | Logout, revocation, or expiration is a terminal state for old session credentials; concurrent updates must not revive the session | Create a race between a refresh request and a session-termination request |
| ST-CLOCK-01 | Client-sent timestamps and durations must not extend session validity | Alter client clocks, timers, and client data then attempt access |
| ST-API-01 | All APIs accepting session credentials enforce corresponding expiration rules, including APIs outside the web UI | Call each enforcement point directly with old credentials |
| ST-REFRESH-01 | Refresh tokens must not mint new credentials for expired sessions and must not restart the session lifecycle | Attempt refresh after idle and absolute deadlines |
| ST-STEPUP-01 | Changing MFA methods requires strong authentication within the last 5 minutes; normal interactions do not refresh this timestamp | Use a valid session whose strong auth is overly old |
| ST-LONG-01 | Example admin streaming connections stop delivering protected data within at most 5 seconds after session invalidation; new privileged messages are always checked before processing | Hold a quiet connection past deadline and try sending messages afterward |
| ST-FAIL-01 | When session state cannot be verified, administrative operations are not accepted; dependency errors grant no extra lifetime | Simulate session store failure and verify behavior |
| ST-UX-01 | UI shows warnings per server deadline and extends only via valid interactions; post-expiry re-auth does not auto-submit sensitive actions | Test background tabs, device sleep, and forms with unsaved changes |

The 5-second limit in the streaming requirement is a separate latency published for the data-push stream in the example. It is not a grace period for HTTP requests or new privileged messages. If business requirements demand stopping data immediately at the deadline, requirements and architecture must be adjusted accordingly.

Timing requirements need a verifiable time source, observation points, and boundary conditions. A manual test waiting “about 15 minutes” is insufficient to conclude every node and access path enforces accurately.

## 11. Decision example for a sensitive operation

Suppose an administrator logs in at 08:00, performs valid activity at 08:10, and has not strongly re-authenticated since login. At 08:12, they request to change their MFA method.

The server must evaluate separate conditions:

1. Does the session exist and remain in an active state?
2. Have the idle deadline and absolute deadline been reached?
3. Does the user have permission to change MFA methods?
4. Is the last strong authentication still within the 5-minute window?
5. Are additional business conditions satisfied?

In this scenario, the session has not hit idle timeout because the last activity was only 2 minutes ago. However, the last strong authentication was 12 minutes ago, so re-authentication is required before the sensitive operation. Opening more pages or calling a token-refresh endpoint must not substitute for that re-authentication.

If the user completes fresh authentication at 08:13, the system must properly record the authentication event and apply post-authentication session policy. Do not arbitrarily reset `createdAt` on every successful request. Starting a new session lifecycle must be a designed decision with audit linkage and proper handling of old credentials.

## 12. Acceptance criteria and boundary scenarios

The scenarios below describe expected verification for requirements, not test results of a real system.

| Scenario | Verification action | Expected result |
|---|---|---|
| Before idle deadline | Send valid request prior to deadline | Accepted and refreshes if qualifying |
| At idle deadline | Send request at timestamp equal to deadline per evaluation clock | Rejected per `now >= deadline` rule |
| Continuous activity | Maintain counted activity until absolute deadline | Still expires absolutely per policy |
| Polling-only tab | Leave tab open with background requests only | Does not advance idle deadline |
| Continuous token refresh | Perform refreshes without counted activity | Does not extend idle or absolute deadline |
| Client clock tampering | Modify clock and local storage data | Does not alter server-side validity |
| Old credential after expiry | Call API directly with copied cookie or token | Rejected per specified timeout scope |
| Two concurrent requests | Race a refresh request against logout or revocation | Does not restore terminated session state |
| Node switching | Send requests for the same session across multiple instances | All points apply the same policy and do not pass via stale cache |
| Cookie still present | Keep cookie after server-side session expires | Cookie cannot revive the session |
| Multiple tabs | Perform valid activity in one tab and check another | Behavior matches published shared-session scope |
| Long-lived connection | Hold WebSocket or stream past deadline | Blocks new operations and stops data within specified limit |
| Machine sleeps then wakes | Pause client past session lifetime | Server rejects old credential; UI does not trust paused timer |
| SSO still active | Application session expires then user returns via SSO | Satisfies new-session and auth-freshness policies without assumption |
| Long-running task in flight | Expires while an accepted task is processing | Applies dedicated rules for continuation, cancellation, and result access |
| Session store failure | Lose connectivity to state source | Does not permit operations requiring authentication |

Beyond API responses, verification evidence should confirm business side effects were not executed when requests were rejected. The UI redirecting to a login page does not prove a server-side task was prevented.

## 13. Logging, configuration, and operations

Logs need to distinguish idle timeout, absolute timeout, proactive revocation, and re-authentication requirements. Do not log session cookies, access tokens, or refresh tokens. Internal identifiers or protected references may be used to link events for investigation.

Useful fields include decision timestamp, event type, applied policy, enforcement point, and outcome. Detail returned to clients should be measured, avoiding turning responses into an oracle for probing other sessions.

Timeout policies should be managed as versioned configuration. When values change, specify whether existing sessions use the old or new policy and from what time. Do not silently extend active administrative sessions merely because a global configuration value increased.

Metrics such as idle-expired session counts, post-expiry rejected requests, re-authentication prompt rates, and state-verification errors help monitor real behavior. They must be read in context: frequent expirations may indicate unsuitable timeouts or confusing UX, or normal behavior of users stepping away from devices.

When deploying new versions, pay attention to timestamp compatibility, time units, and deadline calculation. Confusing seconds with milliseconds, resetting session creation times after restarts, or running mismatched policies across nodes can render time limits meaningless.

## 14. Misleading ways to write requirements

| Insufficient phrasing | Problem | How to clarify |
|---|---|---|
| “Logout after 15 minutes” | No calculation baseline or enforcement scope | Specify idle, absolute, counted activities, and check points |
| “Expired cookie means secure” | Ignores copied credentials and server state | Require server rejection by deadline independent of cookie |
| “Any request means active” | Background polling and heartbeats keep session alive forever | List interaction types allowed to reset idle timer |
| “Refresh token means extending session” | Can bypass lifecycle and inactivity limits | Separate credential lifetime from session lifetime |
| “Checking on WebSocket open is enough” | Connection can outlive the session | Control both new messages and pushed data past deadline |
| “Frontend locked the screen” | APIs can be called directly | Enforce at every point accepting credentials |
| “Cleanup job after expiry will block it” | Depends on cleanup schedule | Check deadline on the access path before taking action |
| “SSO re-login means fresh MFA entered” | Identity provider session may be reused | Verify evidence of authentication freshness and method |

A complete session timeout specification must define when credentials lose privileges, which activities are permitted to alter timestamps, and where those decisions are enforced. UI, tokens, caches, and long-lived connections must all obey the published policy; where latency or exceptions are necessary, their scope and verification criteria must be explicit.
