# Idle Timeout — Inactivity Time Limit of a Session

## 1. What Does Idle Timeout Protect?

Idle timeout, or inactivity timeout, is the time limit during which a session continues to be accepted without activity permitted by policy. Once that period elapses, the backend stops allowing the session to access protected resources until an appropriate reauthentication process is satisfied.

For example, an employee opens an HR record and leaves the machine without logging out. If the session has no inactivity limit, the next person can continue using that employee's identity and privileges. Idle timeout reduces the window during which an unattended session remains usable.

OWASP describes idle timeout in terms of inactivity since the session's last request, while requiring expiration enforcement on the server. Browser timers cannot be the sole decision point because the client can be modified or bypassed. [Source: OWASP Session Management Cheat Sheet, Idle Timeout](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#idle-timeout).

In an IAM system, idle timeout is one part of session lifecycle management. It does not replace MFA, RBAC/ABAC authorization, or device screen locking. An unexpired session also does not by itself prove the person currently holding the machine is the one who originally authenticated.

## 2. Distinguishing Limits Often Grouped Together as Timeouts

| Limit | Reference Milestone | Renewal Condition |
| --- | --- | --- |
| Idle timeout | Most recent valid activity of the session | Activity accepted by policy, before expiration |
| Overall limit of session or authentication cycle | Session creation or accepted reauthentication | Per reauthentication policy; not merely due to requests |
| Cookie lifetime | Time or duration for storing cookie on client | When server re-issues cookie per configuration |
| Token `exp` expiration | Value issued inside the token | Minting new token per separate process |
| HTTP, proxy, or TCP connection timeout | Network connection activity | Connection-layer traffic |
| Evidence freshness for sensitive operations | Most recent authentication satisfying operation requirements | Appropriate reauthentication or step-up |

NIST distinguishes inactivity timeout and overall timeout: session activity refreshes the inactivity limit, while successful reauthentication can refresh both per policy. Different assurance levels have different requirements, so there is no single number suitable for every service. [Source: NIST SP 800-63B-4, Reauthentication](https://pages.nist.gov/800-63-4/sp800-63b.html#reauthentication).

A request loading a profile may refresh the idle timeout, but does not turn stale MFA evidence into newly performed evidence. Similarly, a cookie still sitting in the browser does not mean the session record on the server is still valid.

In the remainder of the lesson, the hypothetical HR portal applies a 15-minute idle timeout and an 8-hour overall expiration milestone for the cycle in question. These are illustrative values chosen by the design team, not a mandatory configuration or a claim of meeting a specific standard.

## 3. Time Model and Boundary Rules

Suppose the backend stores:

```text
last_eligible_activity_at
idle_window
idle_expires_at
overall_expires_at
status
```

Rules for the example:

```text
idle_expires_at = min(
    last_eligible_activity_at + idle_window,
    overall_expires_at
)

Request may proceed only if:
    status == ACTIVE
    now < idle_expires_at
    now < overall_expires_at
```

`now` comes from a server-trusted time source. The client must not send `lastActivity=now` and ask the backend to trust that as a renewal milestone.

Example with no new valid activity after 09:08:

| Time | Event | Server Idle Deadline |
| --- | --- | --- |
| 09:00 | Complete authentication, create session | 09:15 |
| 09:08 | User sends an accepted business request | 09:23 |
| 09:14 | Background request not counted as activity per policy | Still 09:23 |
| 09:23 | Reach deadline | Session no longer accepted for protected access |
| 09:24 | Client sends new request with old cookie | Rejected; not automatically renewed |

In this model, at the exact deadline, the condition `now >= deadline` is used for expiration. Boundaries must be defined consistently across components; do not let one node use `>` while another uses `>=`.

If valid activity occurs at 09:22, the deadline can shift to 09:37 while still not exceeding the set overall milestone. After expiration, new requests must enter session-expired or reauthentication handling, rather than updating the timestamp first and treating the session as never having expired.

## 4. "Activity" Is a Policy Decision

The backend observes requests, messages, and credentials presented by the client. It cannot directly see whether the user is still sitting in front of the screen. Therefore, it must be made clear which event types are used to maintain the session.

For the lesson's HR portal, the design team chooses:

| Event | Renews Authenticated Session Idle in Example? | Reason |
| --- | --- | --- |
| Business request actively initiated by user and accepted | Yes | Reflects activity in the application usage flow |
| Periodic automatic notification fetch | No | Can continue when no user is present |
| Technical heartbeat | No | Proves connection or process is running, not user presence |
| Automatic access token refresh | Not inherently | Re-issuing a token and user activity are two different events |
| Mouse movement on page | Not decided solely on server | Client signals can be fabricated |
| Tab visible without sending interaction | No new evidence on server | Tab visibility is not an authentication event |
| Successful reauthentication | Handled per reauthentication policy | Fresh evidence to establish appropriate new limits |

This table is an illustrative policy on qualifying activity, not the default behavior of every framework. Many containers count all session-bound requests as session access. Excluding polling or heartbeats from security limits requires separate design and enforcement, not merely notes in the frontend.

A "keep session alive" endpoint must also be evaluated against the threat model. If merely holding a bearer cookie allows calling it continuously, an attacker who captures the cookie can also keep the session active. Idle timeout does not guarantee stopping an adversary actively issuing requests.

Do not treat receiving the string `userIsActive=true` as reauthentication. Interaction signals can assist UX, but do not replace passwords, MFA, or authentication methods required by policy.

## 5. Check First, Update After, Never Revive Expired Sessions

A dangerous mistake is setting `last_activity=now` immediately upon receiving a request and checking timeout afterward. That approach causes every request, including requests arriving after the deadline, to extend the session before the expiration decision is made.

Pseudocode for the session store can be organized as follows:

```text
evaluateSession(presentedSessionCredential, activityClassification):
    execute atomically at the authoritative state source:
        now = trustedServerTime()
        session = loadAndVerifyCurrentCredential(presentedSessionCredential)

        if session does not exist or is not ACTIVE:
            return SESSION_NOT_VALID

        if now >= session.idleExpiresAt
           or now >= session.overallExpiresAt:
            markExpiredWithoutRevival(session)
            return SESSION_EXPIRED

        if activityClassification is accepted by server:
            session.lastEligibleActivityAt = now
            session.idleExpiresAt = min(
                now + session.idleWindow,
                session.overallExpiresAt
            )
            saveWithVersionCheck(session)

        return VALID_SESSION_CONTEXT
```

This is an orchestration model, not a complete authenticator. The credential must be verified against the current record before renewal; knowing a session reference code is insufficient to update activity. Before using the context to process resources, account status, tenant, and corresponding access permissions must still be checked. Activity classification must be determined by the server per the designed contract.

Atomicity can be achieved via transactions, appropriate locks, or conditional update operations of the session repository. Do not take a stale snapshot and write back the entire record, as another request may have just revoked or expired the session.

The expiration recording path must also preserve required state. If updating to `EXPIRED` and then throwing an exception causes a transaction rollback, do not rely on an unsaved `EXPIRED` record to decide subsequent requests. Even if cleanup has not run, deadline conditions must still cause requests to be denied.

## 6. Server Timeout, TTL, and Cleanup Serve Different Roles

In a session store with TTL, data may be deleted automatically upon expiration. In another store, a cleanup job may run periodically to remove old records. Both approaches are useful for resource management, but one must know what actually enforces access decisions.

If a record still lingers until the next cleanup run, the backend must still reject it once the deadline has passed. Conversely, a missing session record does not allow recreating an authenticated session merely because an old cookie still exists on the client.

A TTL refreshed on any write can be kept alive by background jobs. Thus, data TTL and authenticated session idle deadline need a clearly defined relationship. When a repository already provides expiration mechanisms meeting requirements, use that mechanism properly instead of adding conflicting TTL layers.

In multi-node systems, all nodes must apply the same policy and session state. Local caches must not auto-renew based on stale information. If required decision data cannot be read, handle the failure per defined policy rather than defaulting to unlimited access.

Time is also security data. Control clock skew between nodes and the session store, use consistent time sources during concurrent updates, and avoid letting a request overwrite a newer timestamp with an older one. For persistently stored deadlines, do not compare monotonic clock values from two different processes as if they share a common epoch.

If optimizing by batching `last activity` updates, evaluate the error margin. Delayed writes can expire users early, whereas an overly relaxed TTL can keep sessions alive longer than intended.

## 7. Examples in Java Servlet and Spring Boot

In Jakarta Servlet, `HttpSession.setMaxInactiveInterval(...)` accepts the maximum seconds between requests before the container invalidates the session. A value of 0 or less means no timeout under this mechanism. [Source: Jakarta Servlet 6.1, HttpSession](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpSession.html#setMaxInactiveInterval(int)).

Configuration example once a valid session already exists:

```java
import jakarta.servlet.http.HttpSession;

public final class SessionIdlePolicy {
    private static final int IDLE_TIMEOUT_SECONDS = 15 * 60;

    private SessionIdlePolicy() {
    }

    public static void configure(HttpSession session) {
        session.setMaxInactiveInterval(IDLE_TIMEOUT_SECONDS);
    }
}
```

The snippet only sets the inactivity interval for the container. It does not add an absolute timeout, does not distinguish polling from active interaction, and does not implement authentication or authorization.

`getLastAccessedTime()` reflects when the container received a request associated with the session; reading or writing session attributes from application code does not automatically change that access time. Do not infer that because a `lastMouseMove` variable in attributes changed, the container now has a user-interaction-based idle policy. [Source: Jakarta Servlet, getLastAccessedTime](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpSession.html#getLastAccessedTime()).

For a Spring Boot application using Servlet, an illustrative configuration is:

```yaml
server:
  servlet:
    session:
      timeout: 15m
```

Spring Boot has the `server.servlet.session.timeout` property; when using Spring Session there is also `spring.session.timeout`. Check which component actually manages sessions in the application and configure the corresponding repository. [Source: Spring Boot, Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html).

Do not confuse session timeout with `server.servlet.session.cookie.max-age`, container connection timeouts, or load balancer timeouts. If the application uses WebFlux or a custom token mechanism, the Servlet configuration above does not automatically apply to that mechanism.

If business requirements dictate counting only meaningful user activity, an additional security deadline layer or an appropriate session repository may be needed. Merely omitting `setAttribute()` calls on a polling endpoint does not guarantee the container stops counting that request as session access.

## 8. Warning UI Must Obey Server Decisions

Frontend countdowns help users understand a session is about to end and avoid losing work. They do not replace backend checks.

The server can provide allowed metadata, such as the current idle deadline, overall milestone, and server time. The client uses them to display warnings, then updates from new responses as needed. There is no need to send session secrets or credential records in this response.

In the HR portal, the "Continue working" button can only extend if the server confirms the session is still valid and the operation meets policy. If the session has expired, the button must take the user into the appropriate reauthentication flow, not merely close the alert box or reset the local counter.

If there is a session status check endpoint, ensure the check request itself does not accidentally keep the security session alive forever. This must be enforced at the layer actually managing idle, especially when the container counts requests as activity by default.

Browsers can throttle timers in background tabs, devices can sleep, and users can modify system clocks. When a tab becomes active again, confirm status with the server rather than trusting that the JavaScript timer ran accurately the entire time.

For long forms, warn and support draft saving per data policy. Do not automatically move sensitive records into `localStorage` to avoid losing data after timeout; draft storage location, read permissions, and draft expiration must also be designed.

## 9. Multiple Tabs, WebSockets, and Long-Running Requests

Tabs sharing a cookie typically share a session. A valid request in tab A can refresh the deadline of the session tab B is using. Closing tab B does not automatically revoke the session used in tab A.

If each tab counts down independently, the UI can report expiration inconsistently. Tabs may exchange status metadata to synchronize the experience, yet only the backend decides whether the session continues.

WebSocket ping/pong or SSE keep-alives do not inherently prove the user is active. A connection opened while the session was valid also does not mean it has the right to stay active forever after the session expires or the account is disabled. Policies are needed for re-checking, message handling, and closing channels when state is no longer appropriate.

For long-running requests, explicitly choose when activity is recorded and when re-checks are needed before sensitive impacts. Starting a file upload, exporting a report, or submitting a job does not by itself prove continuous user presence throughout execution.

Background jobs authorized under a separate model should also not call keep-alive endpoints on the user's behalf. Distinguish the privileges of an accepted task from the right to continue using an interactive session.

## 10. MFA, Refresh Tokens, and SSO After Idle Expiration

When idle timeout occurs, protected resources must not continue accepting the session under the old state. Products may design reauthentication flows or session resumption mechanisms per assurance requirements, but must collect the exact required evidence.

Not every system is forced to always require all factors again in every case. For example, NIST has specific conditions for reauthentication at AAL2 when only inactivity timeout occurred while overall timeout has not yet expired. Choices must follow protection levels and specific policies, not an account's "MFA enabled" flag. [Source: NIST SP 800-63B-4, AAL2 Reauthentication](https://pages.nist.gov/800-63-4/sp800-63b.html#aal2).

A still-valid refresh token can continue requesting access tokens within granted scopes. If an application only checks the signature and `exp` of an access token, the UI session hitting idle expiration may not stop APIs from continuing to operate. Relationships between interactive sessions, tokens, and actual access rights must be defined.

In SSO, the IdP and application may have separate sessions and deadlines. When the application requests reauthentication, the IdP may still have an old session and issue a new assertion without the user presenting fresh evidence. The application must verify required authentication level and freshness, rather than treating every successful redirect as proof the user just reauthenticated. [Source: NIST, Reauthentication in Federation](https://pages.nist.gov/800-63-4/sp800-63b.html#reauthentication).

Idle timeout also does not automatically refresh permissions. If a user is removed from a role in RBAC or ABAC attributes change, new permissions must be enforced per the system's update mechanism, even while the session remains active.

## 11. Selecting Thresholds and Monitoring Impact

Appropriate thresholds depend on resources, environment, and how users work. Shared machines at a reception desk, privileged admin portals, and public content reading apps carry different risk levels.

Consider data currently open on screen, executable privileges, device locking capability, task completion time, and reauthentication workflows. Applicable standards or organizational policies for the system must also be identified before choosing values.

If administrative features have stricter thresholds, the backend must enforce those thresholds on the corresponding APIs. Do not merely put a short timer on the admin screen while the same session can still call privileged endpoints from elsewhere.

Useful metrics include idle-expired session counts, failed reauthentication rates, requests rejected past deadline, polling volume, deadline drift across nodes, and cases where users lose work. Observability data must not contain raw cookies or session tokens.

If changing policy while sessions are active, decide how to apply it to old sessions: immediate effect, after reauthentication, or via a controlled rollout. Storing policy version and verifying enforcement points helps prevent different nodes from applying different thresholds.

## 12. Design Verification Scenarios

| Scenario | Expected Outcome with Lesson's Policy |
| --- | --- |
| No valid activity up to exact deadline | Protected request is denied |
| Valid activity before deadline | Idle is extended without exceeding overall milestone |
| Request arrives after deadline | Does not refresh and revive session |
| Polling runs continuously while user is away | Does not extend security deadline if policy excludes polling |
| Modifying client time or disabling JavaScript | Cannot bypass backend expiration decision |
| Two concurrent update requests | Does not overwrite newer timestamp with older or restore revoked state |
| Cleanup job has not deleted record | Expired session is still rejected |
| Client holds token with valid `exp` while interactive session hit idle | Enforces designed access policy, not trusting UI timer alone |
| Switching tabs or device sleep then wake | UI resynchronizes with server |
| IdP issues new result from old session | Not automatically treated as fresh authentication evidence |
| Threshold changed while sessions exist | Nodes apply the same transition rules |

When testing time logic, use a controllable time source in test environments to verify immediately before, at, and after the deadline. Merely waiting several minutes in real time and watching the browser redirect misses many backend and boundary bugs.

## 13. Practice Exercise

An administrative portal sets a 15-minute idle timeout. The UI checks notifications every 30 seconds and the container counts every request as a session access. JavaScript displays an expiration warning after 15 minutes without mouse movement, yet APIs still accept the cookie. Additionally, a cleanup job runs every 10 minutes and nodes maintain separate session caches.

Propose an alternative design and answer:

1. Is the system currently measuring user inactivity or request inactivity?
2. Which layer must check the deadline so requests are denied even if JavaScript does not run and cleanup has not had its turn?
3. How should polling, status check endpoints, and the "Continue working" button be handled?
4. How must deadlines be updated so competing requests do not revive expired or revoked sessions?
5. When redirecting through the IdP to reauthenticate, what evidence is needed to know the application's requirement has been met?

The plan must specify accepted activities, time sources, boundary rules, and enforcement points. Idle timeout becomes a control of the IAM platform when the backend truly stops accepting sessions per policy, while the UI helps users understand and continue their work through appropriate workflows.
