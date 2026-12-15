# Session Timeout — Lifetime Limits of an Authenticated Session

## 1. Why Must Sessions Expire?

An employee logs in to the administrative portal and steps away from their machine without logging out. The browser still holds the cookie and the application continues receiving requests. If the session has no limit, someone else could use that logged-in state for a long time without re-proving control of the account.

**Session timeout** is a policy defining when a session is no longer accepted because time conditions have elapsed. Decisions need to be enforced where access is checked, typically the server or trusted authentication component, rather than solely via a countdown clock in the UI.

In an IAM platform, timeouts limit how long a prior authentication result may continue to be used. They relate to MFA, account state, SSO sessions, OAuth/OIDC tokens, privileges, and auditing. An unexpired session must still pass revocation checks and RBAC/ABAC authorization; remaining valid time does not by itself grant resource access.

After this lesson, learners can:

- Distinguish idle timeout, absolute timeout, reauthentication timeout, and token expiration.
- Compute when a session loses validity under a specific policy.
- Determine which activities are allowed to extend a session.
- Enforce server-side checks without inadvertently reviving an expired session.
- Handle caching, concurrent requests, polling, and long-lived connections.
- Design warnings before session expiration and appropriate re-login flows.

## 2. Time Limits That Should Not Be Lumped Together

### 2.1. Concept Table

| Mechanism | Reference Milestone | What Moves the Milestone | Purpose |
|---|---|---|---|
| Idle timeout | Most recent valid activity | Activity recognized by policy | End sessions no longer actively used. |
| Absolute timeout | Start of logical session | Does not change merely due to requests or session ID rotation | Limit maximum age of the session in question. |
| Overall timeout under reauthentication model | Most recent valid authentication or reauthentication | Successful reauthentication as required | Limit duration of trust in an authentication event. |
| Authentication freshness for sensitive operations | Most recent suitable authentication evidence | Step-up or appropriate reauthentication | Require fresh evidence before an action. |
| Cookie lifetime | Time or duration specified by cookie | Server issues new cookie per corresponding mechanism | Manage browser retention or sending of cookie. |
| Access/refresh token lifetime | Token issuance policy | Mint or rotate token per protocol | Limit validity of credentials issued to client. |

**Absolute timeout** in this lesson is used in the sense of a fixed limit on a logical session. If a product allows reauthentication to reset certain counters, it must clearly define which counters and whether a new logical session is created.

### 2.2. Two Terminologies to Cross-Reference

[OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#automatic-session-expiration) distinguishes idle timeout from an absolute limit calculated from session creation. [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html) describes inactivity and overall timeouts; successful reauthentication within a session resets both counters in that model.

Therefore, do not merely look at a configuration name `sessionTimeout` and assume it has the same meaning in every system. One must know the calculation milestone, reset events, and enforcement point. A product may apply an additional hard session limit alongside reauthentication periods.

### 2.3. Rotation Is Not Reauthentication

Rotating the session ID helps manage the session secret, but does not by itself prove the user just re-entered a password or completed MFA. Similarly, minting a new JWT from a refresh token is not inherently a user reauthentication.

If every ID rotation or token refresh resets the session age milestone, a session can exist indefinitely even when policy claims to have an absolute timeout. The logical session milestone must be kept separate from the creation time of the current ID or token.

## 3. Calculating Expiration Time

### 3.1. Two-Limit Model

Suppose the application chooses an illustrative policy:

```text
idleTimeout     = 15 minutes
absoluteTimeout = 8 hours

idleDeadline      = lastQualifiedActivityAt + idleTimeout
absoluteDeadline  = sessionStartedAt + absoluteTimeout
effectiveDeadline = min(idleDeadline, absoluteDeadline)

Session is time-valid when now < effectiveDeadline.
```

These two values are for explanation only, not a universal recommendation for every system or a claim of meeting any AAL. At the exact deadline timestamp, the session is considered expired under this policy.

A session being time-valid is only one condition. Revoked state, restricted account, insufficient authentication level, or lack of permissions can still cause a request to be denied earlier.

### 3.2. Timeline Example

A session starts at 09:00 and has its last valid activity at 09:10:

| Milestone | Idle Deadline | Absolute Deadline | Outcome |
|---|---|---|---|
| 09:10 after valid activity | 09:25 | 17:00 | Session is valid. |
| 09:24 new valid activity occurs | 09:39 | 17:00 | Only idle deadline shifts. |
| 09:39 no new activity | 09:39 | 17:00 | Idle timeout expired. |
| 17:00, assuming continuous activity prior | Potentially later than 17:00 | 17:00 | Absolute timeout expired. |

The last two rows describe two different progressions. A session that expired at 09:39 does not automatically revive itself to continue until 17:00.

### 3.3. Milestones That Should Be Stored Separately

A session may need `session_started_at`, `last_qualified_activity_at`, `authenticated_at`, `mfa_verified_at`, `revoked_at`, and version. These fields serve different purposes; do not use a single `updated_at` for everything.

For example, updating locale or writing cache must not alter when the user completed MFA. A data export action may require fresh MFA even while the session remains actively used.

## 4. Which Activities Are Allowed to Extend Idle Timeout?

### 4.1. Network Activity and User Presence

An application may poll every minute to fetch notifications. If every request refreshes the idle timeout, an abandoned tab can also keep the session alive continuously.

| Activity | Evaluation in Illustrative Policy |
|---|---|
| User performs a valid authenticated action | May update session activity. |
| Notification polling or background data refresh | Does not inherently prove the user is present. |
| WebSocket ping or heartbeat | Proves connection is alive, not necessarily user activity. |
| Automatic token refresh | Does not inherently refresh authentication time or user presence. |
| Loading images, static assets, or health checks | Should not become a keep-alive mechanism by accidentally attaching cookies. |
| Request rejected due to missing auth or expired session | Must not be used to restore the session. |
| Mouse/keyboard events in browser only | Supports UX; not a trusted server-observed timestamp. |

Depending on the product, idle may be defined as having no session-bound requests or having none of a selected set of interactions. These two approaches produce different behavior. Decisions must be documented and framework capabilities verified before applying.

If a framework automatically counts every request as activity, excluding polling from idle may require a separate mechanism. Merely skipping an update to a custom field does not guarantee the container has stopped extending its own session.

### 4.2. Do Not Treat the Client as an Authoritative Time Source

Do not accept `lastActiveAt` from JSON and save it as valid activity. Clients can claim future times, replay values, or send automated keep-alive signals.

If there is a "continue session" endpoint, the server must verify the current session, policy, and corresponding request protections before accepting activity. The continue button only works if the session is still in an allowed state; it is not a reauthentication method for an expired session.

Idle timeout has a natural limitation: an adversary who stole a session can generate user-like activity. Therefore, it must be combined with hard limits, revocation, session secret protection, and reauthentication for sensitive actions.

### 4.3. Multiple Tabs and Multiple Devices

If tabs share the same cookie and session, accepted activity in one tab can extend idle for the entire session. Another tab counting down independently may not know the first tab just interacted.

Different devices usually have different sessions and separate deadlines. Do not automatically merge all activity of a user ID into a single shared idle timestamp if that causes one active device to keep all other devices logged in.

## 5. Server-Side Checks and Session Termination

### 5.1. Request Processing Flow

```mermaid
flowchart TD
    A[Receive request and identify session] --> B[Read authoritative state]
    B --> C{Revoked or expired?}
    C -->|Yes| D[Deny access and terminate session per design]
    C -->|No| E[Check permissions and auth freshness]
    E --> F{Conditions met?}
    F -->|No| G[Deny or require appropriate verification]
    F -->|Yes| H[Execute permitted operation]
    H --> I[Update activity if request qualifies]
```

The activity-writing path requires concurrency control alongside state checks. The diagram describes logical conditions; the implementation must not leave a gap where an older request overwrites a newer revocation or session termination decision.

### 5.2. Check Expiration Before Updating Activity

A common wrong order:

```text
receive request -> lastActivity = now -> check now - lastActivity
```

After that assignment, the inactivity gap is always near 0. The first request after many hours could revive a session that should have expired.

Order that must be guaranteed:

```text
read old timestamp -> check old timestamp and current state
    -> only update activity if still valid and permitted by policy
```

When an endpoint needs to report the session has expired, avoid inadvertently creating a new session via an API that auto-initializes sessions. A new anonymous session, if the application needs one, must be distinguished from a terminated authenticated session.

### 5.3. Logical Expiration Differs from Data Cleanup

A session cleanup job may run periodically. The store still containing a record past its deadline does not mean that record is still accepted.

Time checks on the access path are a security condition; deleting expired records also serves resource and data management. Do not wait solely for an hourly job to decide when a session loses validity.

When terminating a session, invalidate server-side state and delete the appropriate cookie on the client. Cookies need the exact scope of name, path, and domain for deletion to take effect. Deleting one cookie does not handle other remaining tokens or remember-me mechanisms.

## 6. Java Example: Idle and Absolute Timeout Policy

### 6.1. Repository-Independent Evaluation Function

The following Java 17 example uses a hard age limit for a logical session. It does not automatically reset the milestone on reauthentication; the application must decide whether reauthentication creates a new logical session or applies another counter.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class SessionTimeoutPolicy {
    public enum Decision {
        ACTIVE,
        IDLE_EXPIRED,
        ABSOLUTE_EXPIRED,
        REVOKED,
        INVALID_TIME
    }

    public record Limits(Duration idle, Duration absolute) {
        public Limits {
            Objects.requireNonNull(idle);
            Objects.requireNonNull(absolute);
            if (idle.isZero() || idle.isNegative()
                    || absolute.isZero() || absolute.isNegative()) {
                throw new IllegalArgumentException("Timeout must be positive");
            }
        }
    }

    public record SessionTimes(
            Instant startedAt,
            Instant lastQualifiedActivityAt,
            boolean revoked) {
        public SessionTimes {
            Objects.requireNonNull(startedAt);
            Objects.requireNonNull(lastQualifiedActivityAt);
            if (lastQualifiedActivityAt.isBefore(startedAt)) {
                throw new IllegalArgumentException("Invalid session timeline");
            }
        }
    }

    public Decision evaluate(SessionTimes session, Limits limits, Instant now) {
        Objects.requireNonNull(session);
        Objects.requireNonNull(limits);
        Objects.requireNonNull(now);

        if (session.revoked()) {
            return Decision.REVOKED;
        }
        if (now.isBefore(session.lastQualifiedActivityAt())) {
            return Decision.INVALID_TIME;
        }

        Instant absoluteDeadline = session.startedAt().plus(limits.absolute());
        if (!now.isBefore(absoluteDeadline)) {
            return Decision.ABSOLUTE_EXPIRED;
        }

        Instant idleDeadline = session.lastQualifiedActivityAt()
                .plus(limits.idle());
        if (!now.isBefore(idleDeadline)) {
            return Decision.IDLE_EXPIRED;
        }
        return Decision.ACTIVE;
    }
}
```

The function returns a clear reason and does not mutate timestamps. If both deadlines have passed, the example prioritizes the absolute reason; this is an internal classification choice and does not make the session valid any longer.

`now` must come from a trusted server clock, which can be supplied via `Clock` for testing. Configurations and timestamps should be reasonably bounded on input so time arithmetic does not encounter out-of-range data.

`INVALID_TIME` is the example's conservative handling when the current time precedes stored activity. Real systems need clear policies for clock skew and errors; do not silently allow a future timestamp to extend a session indefinitely.

### 6.2. Evaluation Function Does Not Yet Solve Concurrent Updates

An `ACTIVE` result only describes the snapshot just read. Before updating activity or performing sensitive side effects, ensure the snapshot has not been revoked or altered in a way that invalidates the prior decision.

The storage layer can use locks, versions, and corresponding conditional updates. Do not copy an entire stale snapshot object and write it back, as that can restore `revoked=false` after another process revoked the session.

### 6.3. Configuring Idle Timeout in Jakarta Servlet

With a properly established `HttpSession`, the inactivity interval can be configured:

```java
// This API's unit is seconds; 15 minutes is a policy example.
session.setMaxInactiveInterval(15 * 60);
```

[Jakarta Servlet 6.0 HttpSession](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/http/HttpSession.html) specifies that this parameter is in seconds; a value of 0 or negative indicates the session never times out under this mechanism. This configuration does not inherently provide an absolute limit for the authenticated session.

The container tracks requests associated with the session; it does not know for certain which activities are user interactions. If business-level idle is needed, the container mechanism must be coordinated with application policy. Also do not use `getCreationTime()` of an old anonymous session as the login milestone without clearly defining where the logical session begins.

## 7. TTL, Caching, and Updates in Multi-Node Systems

### 7.1. TTL Is a Tool, Not the Entire Policy

A session store may use TTL to automatically delete records. If every request resets TTL to 15 minutes, that mechanism only represents a sliding limit; it does not ensure the session ends 8 hours after the initial milestone.

In the two-limit model, remaining retention time can be calculated as:

```text
remainingIdle     = idleDeadline - now
remainingAbsolute = absoluteDeadline - now
remainingLifetime = min(remainingIdle, remainingAbsolute)
```

Only update TTL when the session is still valid and the request qualifies. Do not assign a positive TTL to a session whose deadline has already passed. Unit rounding in the store must be understood: records might be cleaned up slightly early or late, yet logical checks must never permit access past the deadline just because the record still exists.

### 7.2. Concurrency and Activity Update Ordering

Two requests may start close together and finish out of order. If the older request writes a smaller timestamp after the newer request, it can push the activity milestone backward and expire the user prematurely.

Updates can take the maximum of server-accepted timestamps, combined with version and state checks. However, a `max` operation is insufficient if applied after the session has expired or been revoked; validity conditions must be checked during the update operation.

```text
at the authoritative state source:
    check session is not revoked
    check deadlines against stored milestones
    if request qualifies and session is still valid:
        update lastActivity to server-accepted time
        preserve absolute milestone of logical session
        increment version or perform equivalent atomic update
    else:
        do not extend session
```

Do not unthinkingly measure activity from response completion time. A very long-running request could extend idle merely because the task finished late. Define the request-accepted timestamp or appropriate interaction milestone and apply it consistently.

### 7.3. State Caching and Store Failures

If node A terminated a session while node B still holds an old snapshot, node B may continue allowing access. Cache duration, invalidation mechanisms, and verification behavior must be bounded to acceptable latency.

When mandatory session state cannot be read, do not default to `ACTIVE` or synthesize a new timestamp. For operations requiring that state, deny temporarily per incident policy and classify the operational error properly. A database failure does not prove the user actually hit idle timeout.

If optimizing by batching activity updates every few requests or intervals, calculate maximum deadline drift and behavior when the process stops. Reducing writes must come with defined trade-offs, without breaking guarantees promised by the policy.

### 7.4. Clocks and Configuration Changes

Nodes need a consistent time source sufficient for the risk level. Clocks jumping backward or fast can cause sessions to extend or expire prematurely. Monitor drift and choose clear tolerances; do not add large "grace periods" at multiple layers and inadvertently stack valid lifetime.

Monotonic clocks are useful for measuring intervals within a single process, yet values like `nanoTime()` are not shared timestamps for storing and comparing across machines or restarts. Distinguish local elapsed-time measurement from meaningful timestamps in a distributed session store.

When changing timeout policy, decide whether it applies immediately to existing sessions or only to new sessions. Policy version or precomputed deadlines can be stored with the session. Do not let some nodes apply new configuration while others keep extending under old configuration without observability.

## 8. Cookies, JWTs, Refresh Tokens, and SSO

### 8.1. Browser Expiration Does Not Replace Server Expiration

A cookie still existing does not prove a session is still valid. The server must reject expired sessions even when the browser still sends the exact session ID.

An expired cookie also does not automatically revoke stolen copies. A "session cookie" tied to the browser session can also be affected by browser session restore features. Closing a window or clearing data on one client is not proof that all related credentials have been invalidated.

If there is a "remember me" feature, define under which conditions it may recreate a session. If every idle-expired session is automatically recreated by a remember-me credential without appropriate bounds, actual behavior may no longer match the timeout semantics expected by users or the organization.

### 8.2. JWT `exp` Does Not Represent Idle Timeout

[RFC 7519, Section 4.1.4](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.4) specifies `exp` as the JWT expiration time; on or after this time, the token must not be accepted under this check, with small clock skew allowance if the system chooses to apply one.

`exp` does not inherently know how long the user has been inactive. A JWT issued for 30 minutes may remain unexpired even though session policy requires ending after 15 minutes of inactivity.

If a resource server only verifies the JWT signature and expiration without receiving updated session state, it cannot inherently know a local idle timeout occurred. The design needs to choose a coordination approach: state checks, introspection, appropriate token lifetimes, or another model with explicit validity bounds.

### 8.3. Refresh Tokens Are Not Proof of Presence

Access token refresh can occur automatically. It does not by itself prove the user is sitting at the device or just reauthenticated. Do not use the refresh timestamp as `mfa_verified_at` or a new authentication milestone.

One model may require checking the session/grant before refreshing and blocking refresh when the corresponding session has ended. Another model may allow refresh tokens to exist independently of the web session to serve client needs. Both need their semantics and limits documented in the design.

If claiming session expiration ends all access, both issued access tokens and related refresh tokens must be addressed. If only the web session ends, do not describe it as revoking all OAuth access for the user.

### 8.4. Application Sessions and IdP Sessions May Expire Differently

In SSO, the relying party application and the IdP may hold separate sessions. When the application session expires, the browser may be sent back to the IdP and receive a new assertion from a still-valid IdP session.

That does not automatically ensure the user just re-entered a password or MFA. The relying party needs to evaluate the returned authentication information against policy, use protocol capabilities to request fresh authentication when appropriate, and verify the received evidence.

If authentication freshness is required for administrative operations, merely rotating the local session ID or traversing an SSO redirect is insufficient. Appropriate authentication time and level must be checked rather than treating every successful callback as fresh evidence.

## 9. Experience Before and After Session Expiration

### 9.1. Warnings Before Termination

The UI can display a warning when approaching idle timeout and offer the user an option to continue if policy permits. The server supplies the deadline or remaining time; the client uses them to support UX, not as the final decision source.

A message might read:

> Your session is about to end due to inactivity. You may continue working if your session is still valid. Please save your changes before leaving the page.

Warnings should have clear wording, be keyboard-accessible, and work with assistive technologies. Avoid relying solely on colors or blinking timers without explaining the required action.

### 9.2. The Continue Button Must Not Bypass Limits

When the user clicks continue, the backend re-checks state. If idle, absolute, or revocation has already occurred, do not extend the session merely because the UI still displayed an old modal.

A "keep me signed in" button firing automatically on a timer changes the meaning of the idle policy. If the product has a session-maintenance mechanism based on device or specific interaction, it must be designed and evaluated explicitly, not emerge as an accidental frontend side effect.

With a hard absolute timeout, a continuously active user must still go through establishing a new session as required. The warning should indicate that reauthentication will be needed, rather than promising that one button click can always extend.

### 9.3. Re-Login and Unsaved Drafts

When a session expires, the application should preserve a valid path for the user to log in again. Return URLs must be controlled to avoid turning into arbitrary redirects. Do not automatically replay a state-changing operation simply because re-login succeeded.

If draft retention is permitted, sensitive data, storage location, and retention duration must be evaluated. Storing data in local storage on a shared machine can create another risk; do not treat preserving UX as a reason to store all forms without bounds.

Multiple tabs can use client-side signals to synchronize warnings or login screens. Whether or not that mechanism runs, the backend must still validate the session on the next request.

## 10. Long-Running Requests, WebSockets, and Background Work

### 10.1. Requests Accepted Before the Deadline

A request may be accepted at 16:59 and finish at 17:05, while the absolute deadline is 17:00. Timeout does not automatically cancel running threads or roll back effects already begun.

The system must define per-action policy. A short read operation may be evaluated upon receipt; sensitive data exports, privilege transfers, or credential changes may need re-checking before the point of impact. There is no single generic task-cancellation policy suitable for all business logic.

If a request is denied at a re-check point, transaction outcomes and responses must remain consistent. Do not create situations where business logic already executed yet the client is told it did not happen without reconciliation and safe idempotency handling.

### 10.2. An Open Connection Does Not Mean a Valid Session

WebSockets or event streams can outlive a session. Checking only at the handshake and keeping privileges for the lifetime of the connection fails to enforce policy when the deadline arrives.

Mechanisms are needed to terminate connections, check periodically, or check per message/action depending on the model. Network ping/pong does not by itself prove user presence. Sensitive data should not continue to be sent after the corresponding session is no longer accepted by design.

### 10.3. Distinguishing Background Work from User Sessions

An authorized task may need to run after the user closes the application. In that case, authorization scope, cancellation capability, and separate authorization evidence must be defined. Do not keep a human user session alive indefinitely just so background work can continue.

Workload identities, client credentials, or job tokens have separate lifecycles. User session expiration is not inherently a mechanism for rotating or revoking all workload credentials, unless the architecture has bound them to that scope.

## 11. Choosing Policies and Recording Outcomes

### 11.1. Policy by Risk and Purpose

| Context | Considerations |
|---|---|
| Privileged admin portal | Shared machines, operation impact, and MFA freshness. |
| Learning portal with long authoring times | Warnings, safe draft saving, and real interaction vs. polling. |
| Managed devices | Device binding, screen lock, and supported session persistence. |
| Mobile applications | Background activity, offline periods, and independently existing tokens. |
| Recovery or step-up flows | Narrow scope, separate duration, and completion conditions. |

Shorter timeouts can reduce the window to use a stolen session, yet overly aggressive timeouts can cause users to lose data or look for workarounds. Real behavior must be measured and impact tested while preserving defined security requirements.

### 11.2. Events and Metrics

An internal event might record:

```text
event_type: SESSION_TERMINATED
session_ref: internal-session-reference
reason: IDLE_TIMEOUT
policy_version: session-policy-v3
decision_source: session-store
```

`session_ref` is a non-privilege-granting reference, not a session cookie or bearer token. Do not log session credentials in audits, traces, or error messages.

Metrics can track terminated sessions by reason, clock errors, synchronization latency, reauthentication rate, and requests encountering session store errors. Do not use raw session IDs, emails, or user IDs as unbounded metric labels.

Distinguish rejected sessions from how many records a cleanup job deleted. If an expiration event must be logged when no request arrives, a mechanism to observe the corresponding deadline is needed; do not use cleanup cron execution time as accurate evidence of last use.

## 12. Scenarios to Verify During Implementation

The following criteria can be tested using controllable clocks, simulated sessions, and concurrent requests. There is no need to wait hours in real time to test boundaries.

| Scenario | Expected Outcome |
|---|---|
| Slightly before idle deadline | Still valid if other conditions pass. |
| At exact idle deadline | Rejected per rule `now >= deadline`. |
| Valid activity before idle deadline | Idle shifts; absolute milestone stays unchanged. |
| Continuous activity up to absolute deadline | Session still expires under hard limit. |
| First request after an overly long interval | Does not update activity to revive session. |
| Polling or heartbeat runs while user is away | Behavior matches published activity definition. |
| Old request writes after new request | Does not move milestone backward or restore revoked state. |
| Delayed TTL cleanup or cached record remains | Logic checks still reject expired session. |
| Another node holds stale state | Inconsistency window is bounded and observed. |
| Clock jumps backward or timestamp stored in future | Does not silently extend session; errors handled per policy. |
| Rotate session ID or refresh JWT | Does not automatically reset authentication or session age milestone outside design. |
| RP session expires while IdP session exists | Checks sufficient reauthentication requirements, not relying solely on redirect success. |
| WebSocket remains open after deadline | Does not continue access outside policy scope. |
| Long request crosses deadline midway | Behavior at checkpoints and business impact match design. |
| Temporary loss of session store | Does not default to allowing access via self-created state. |
| User clicks continue after session already expired | Redirects to appropriate authentication flow; does not extend old session. |

## 13. Common Design Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using only JavaScript to log out | Client can bypass or timer fails to run | Enforce deadlines on the backend. |
| Equating cookie `Max-Age` with server session | Credential presence or loss on client does not fully reflect state | Manage the two lifecycles separately. |
| Updating `lastActivity` before checking | Expired session can revive | Check old state before conditional update. |
| All polling keeps session alive despite presence policy | Abandoned tab stays active indefinitely | Define activity and coordinate with framework. |
| Every rotation resets absolute milestone | Loses true session age limit | Keep logical session milestone independent. |
| Treating refresh token as new MFA | Grants trust level without evidence | Keep authentication and freshness milestones separate. |
| Relying only on cleanup job | May accept expired sessions before cron runs | Run logic checks on the access path. |
| Treating timeout as replacement for revocation | Cannot react quickly when account is compromised | Have dedicated revocation mechanisms and state. |
| Leaving long requests or persistent connections undefined | Access may persist past intended lifetime | Design appropriate checkpoints and termination. |

## 14. Design Exercise

An administrative portal has a web session with a 15-minute idle timeout and an 8-hour hard limit. The frontend polls every minute, has three tabs sharing the session, a WebSocket receiving events, and a data export feature running for 20 minutes. The application logs in via an IdP and has a separate access token for APIs.

Identify the timestamps to store, which activities are allowed to extend idle, how to check before updating, and how to preserve the hard limit when rotating the session ID. Clarify behavior when the user clicks continue after the deadline, when the WebSocket remains open, and when another tab just performed a valid action.

Then describe the reauthentication conditions via the IdP, the scope where the access token remains accepted, and the policy for the data export task crossing the deadline. The design must specify the authoritative source deciding whether the session remains valid, rather than merely configuring a countdown timer in the browser.
