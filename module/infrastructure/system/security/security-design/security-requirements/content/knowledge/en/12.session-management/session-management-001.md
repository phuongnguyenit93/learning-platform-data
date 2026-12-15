# Session requirement

## 1. What problem do session management requirements solve?

After a user authenticates successfully, the application needs to identify who subsequent requests belong to and under what conditions they are permitted to execute. Session management governs that continuity: session establishment, session usage, renewal, trust-level changes, and session termination.

If the requirement only states that “the user must be logged in”, the design still leaves many critical questions open:

- How long does a successful login grant access?
- Does closing the browser terminate access?
- Can a stolen token still be used after the user logs out?
- When an account is locked, when do sessions on other devices lose validity?
- Is an already logged-in session sufficient to change a payout destination account?
- Does the system recheck permissions after a user is removed from a tenant?

A session requirement is the set of requirements defining the mandatory behavior of a session in those scenarios. In security requirements design, the goal is not merely choosing cookies or tokens, but linking risks to behavior, enforcement points, and verifiable evidence.

A valid session is not a permit to access every resource. Every request must still pass authorization checks appropriate for the user, action, resource, and current context.

## 2. Define concepts before writing requirements

| Concept | Role | What should not be inferred |
| --- | --- | --- |
| Account | Represents a principal in the administrative domain | Account existence does not mean an active valid session exists |
| Authentication event | Verification of login credentials at a point in time | Authenticating once does not guarantee the assurance level remains unchanged forever |
| Session | A lifecycle-bound access relationship between a client and the system | A user does not necessarily have only one session |
| Session credential | Evidence sent by the client to bind a request to a session | Possession of the credential may suffice for impersonation if no other binding exists |
| Access token | Credential authorizing access according to the system’s semantics and scope | An unexpired token does not guarantee the account has not been locked |
| Refresh token | Credential used to obtain a new access token according to policy | Revoking a refresh token does not automatically revoke all issued access tokens |
| Authentication context | Method, timestamp, and assurance level of authentication | A newly issued cookie does not prove the user just re-authenticated |
| Authorization context | Permissions, tenant, and applicable access conditions | Permissions at login time may no longer be valid on a subsequent call |

In web applications, a cookie may contain only a random session identifier, with session state stored on the server. Another architecture uses tokens containing integrity-protected claims, combined with a refresh token store or revocation state.

“Using JWT” and “using sessions” are not mutually exclusive choices. A system using JWTs can still have logical sessions, login lifecycles, and revocation requirements. The scope of the term “session” must be agreed upon in the documentation so teams do not implement it differently.

### Distinguishing application sessions from federated login sessions

When an application uses an identity provider, the following may exist simultaneously:

- The application session.
- The session at the identity provider.
- Access tokens and refresh tokens for APIs.
- Sessions on other devices or applications.

Logging out of one application does not by default terminate all of the states above. Requirements must state the logout scope and expected behavior when the user returns to the application.

## 3. Start from assets, user journeys, and risks

An internal portal that only displays announcements has a different risk profile from a system that allows changing payment beneficiaries. A session policy should not be chosen simply by copying a timeout number.

At minimum, the following must be described:

1. Protected data and actions.
2. Client types: browser, mobile app, shared device, or administrative tool.
3. Account model, tenant model, and login mechanism.
4. Normal scenarios: login, long work sessions, screen switching, permission changes, logout.
5. Abnormal scenarios: lost device, token exposure, locked account, session store outage.
6. Availability needs and recovery capabilities when a session is terminated.

For example, a clerk using a teller workstation may step away without closing the browser. A session that persists too long increases the chance someone else continues operating. However, a timeout that is too short can cause lost drafts and drive users to work around controls.

Security requirements need to address both unauthorized access risk and legitimate recovery experience, such as preserving drafts according to policy while still requiring re-authentication before submitting a transaction.

| Risk | Consequence | Corresponding requirement group |
| --- | --- | --- |
| Guessing or obtaining a session credential | Hijacking another user’s session | Secure credential generation, transport protection, and storage protection |
| Retaining a pre-login session identifier | Session fixation | Rotate credential at trust-state transitions |
| User leaves the device | Another person uses the open session | Idle timeout, UI lock, and server-side checks |
| Credential remains usable after logout | Ended session still grants access | Scoped revocation with clear timelines |
| Permissions reduced while session retains old permissions | Access exceeding current authorization | Update or re-evaluate authorization context |
| Stolen refresh token | Attacker maintains access | Protection, lifetime limits, and reuse detection when supported by design |
| Sensitive operation called from an old session | Abuse of a hijacked or unattended session | Re-authentication or step-up authentication |
| Lost connection to session store | Bypassed checks or service disruption | Predefined failure policy, caching, and recovery |

## 4. Lifecycle model and state transitions

A conceptual model helps identify where requirements must exist:

~~~text
Unauthenticated
    |
    | authentication succeeds, establish new session
    v
Active session
    |-- sufficient inactivity duration --> Idle expired
    |-- maximum age reached -------------> Absolute expired
    |-- logout / lock / revocation ------> Terminated
    |
    | sensitive action needed
    v
Re-authentication required
    |-- succeeds --> Permitted within approved scope
    |-- fails    --> Deny action, handle session per policy
~~~

In practice, an active session may be allowed to read ordinary data while not yet meeting the conditions to perform sensitive operations. Therefore, “requiring re-authentication” does not necessarily mean the entire session has become invalid.

For each state transition, define:

- Trigger event and where it originates.
- Transition conditions.
- Which state or credential must change.
- Maximum time for the change to take effect.
- Behavior on concurrent requests and long-lived connections.
- Audit evidence and operational responsibility.

### Anonymous sessions and authenticated sessions

An application may create a pre-login session to manage a shopping cart or UI state. Upon successful authentication, it must ensure that a credential an attacker could know beforehand does not continue to represent the logged-in session.

Carrying over valid data from an anonymous session to an authenticated session requires clear rules. Do not blindly copy all attributes, especially permission, tenant, or authentication-level information influenced by the client.

## 5. Requirements for establishing and protecting sessions

### 5.1. Establishment conditions

Only establish an authenticated session after all mandatory login conditions are met. If a flow requires multiple steps, completing the first step must not create a session with privileges equivalent to completing the entire flow.

The server must bind the session to a principal and authentication context from a trusted source. Do not accept a client-asserted user ID, role, or tenant as the basis for issuing a session.

A new credential must be unpredictable and have a clearly defined usage scope. If an opaque random session identifier is chosen, internal requirements can be set on entropy and cryptographic random number generators; do not use sequential strings or combinations of predictable attributes.

For example, an internal policy might require at least 128 bits of randomness for an opaque session identifier. This is an illustrative system design decision and does not replace evaluating the entire mechanism for generating, transmitting, and validating session identifiers.

### 5.2. Rotating credentials at trust boundaries

Events that should be evaluated for rotating or invalidating credentials include:

- Successful login.
- Elevating authentication assurance or switching to privileged permissions.
- Changing the principal in an approved impersonation mechanism.
- Detecting credential exposure.
- Other events required by policy.

The specification must explicitly state when the old credential is rejected. Issuing a new credential while the old credential continues to hold full privileges does not by itself resolve session fixation or credential exposure.

Periodic credential rotation is not necessarily re-authentication. Nor may credential rotation be treated as a reason to extend the absolute lifetime of a session indefinitely.

### 5.3. Protection in transit and at rest

For web applications using cookies, the `Secure`, `HttpOnly`, and `SameSite` attributes must be configured appropriately for the usage flows. Restricting `Domain` and `Path` helps limit where cookies are sent, but `Path` should not be treated as a security boundary between untrusted applications on the same host.

`HttpOnly` restricts JavaScript from reading the cookie; it does not prevent all impacts of XSS. Malicious code running in the application can still send actions under the victim’s session. `SameSite` can help mitigate some cross-site request flows, but it does not replace all CSRF defenses.

Do not place session credentials in URLs, logs, or error messages. URLs easily enter browser history, observability systems, or unintended intermediaries.

For non-browser clients, require storage mechanisms suited to the platform and threat model. Do not assume a single token storage rule fits every client type.

### 5.4. Device and context identification

IP address, user agent, or location can assist in risk detection, but they are not conclusive proof of who is holding the device.

Hard-binding a session to an IP address can disrupt users when changing networks while failing to stop attackers sharing the same egress network. If risk signals are used to lock a session or require re-authentication, conditions, false-positive handling, and recovery paths must be specified.

## 6. Timing and renewal requirements

Different timeout types have distinct meanings:

| Timeout | What it bounds | Question to specify |
| --- | --- | --- |
| Idle timeout | Duration without activity counted as valid | Which activities update the last-activity timestamp? |
| Absolute timeout | Maximum age of a defined session or login chain | May rotation and refresh alter the origin timestamp? |
| Access token lifetime | Window during which an access credential is accepted | How does token expiry affect the logical session? |
| Refresh token lifetime | Ability to continue requesting access credentials | What absolute limit and revocation conditions apply? |
| Recent authentication window | Time allowed to use authentication evidence before an action | Which events reset the authentication timestamp? |
| “Remember me” lifetime | Ability to return without re-entering full credentials | How does it differ from an actively privileged session? |

### Idle timeout is not just a UI timer

If the UI transitions to the login screen while the server still accepts the old credential, the expiration requirement is not fully enforced.

Define which activities reset the idle timer. For example, background polling, heartbeats, hidden tabs, or automatic token refresh may continue sending requests even after the user has left the machine.

If every background request refreshes the session, the “expire when the user is inactive” policy may never trigger. If UI events are used to detect user activity, recognize that the client can be modified; that data must not be treated as strong evidence that a legitimate principal is present.

### Example timeout semantics

Suppose an application chooses a 15-minute idle timeout and an 8-hour absolute timeout. These values are examples only.

~~~text
createdAt       = timestamp when the defined session started
lastActivityAt  = timestamp of the most recent policy-recognized activity
idleLimit       = 15 minutes
absoluteLimit   = 8 hours

The session is no longer accepted when:
now >= lastActivityAt + idleLimit
or
now >= createdAt + absoluteLimit
or
the session has been revoked
~~~

This is a policy description, not complete implementation code. Time tolerance, time source, cross-node synchronization, and check ordering must also be decided.

Do not update `lastActivityAt` before determining whether the session is still valid. Doing the reverse allows a request arriving after the deadline to revive the session.

At the exact time boundary, the policy must be consistent. Using “greater than or equal to” as in the example above defines boundary test cases; if the system chooses different semantics, document them explicitly.

### Renewal and re-login

Refresh tokens, “remember me”, or an identity provider session can produce new credentials without requiring the user to re-enter a password. Decide whether that suffices to start a new logical session or is only a renewal within the same limit.

If the goal is to force re-authentication after a maximum login age, automatically creating a new application session from an old federated login session must not silently bypass that limit.

The time a token is issued and the time the user actually authenticated are two different facts. Specifications for sensitive actions should rely on the appropriate authentication timestamp, not merely on a token that looks recent.

## 7. Logout, revocation, and account-change events

### 7.1. Define termination scope

“Successful logout” must have a concrete meaning for both server and client.

Possible distinct behaviors include:

- Logging out the current session.
- Logging out all sessions of the same user in the application.
- Revoking a single device’s session.
- Revoking all credentials belonging to a login chain.
- Terminating the application session and requesting federated session termination according to the capabilities of the parties.

The UI must accurately reflect the scope the system enforces. Do not display “logged out of all devices” if the backend only deletes the cookie on the current browser.

Deleting cookies or tokens on the client cleans up client-side state, but it does not guarantee a stolen copy of the credential can no longer be used. Requirements must specify when the server stops accepting the relevant credentials.

### 7.2. Issued credentials and open connections

In an architecture with local access token verification, revoking a refresh token may prevent issuing new tokens while existing access tokens remain usable until they expire.

If blocking faster than the token lifetime is needed, a corresponding mechanism must exist, such as checked revocation state, session versioning, or a mechanism to distribute decisions to enforcement points. The requirements document describes the outcome and time limit; the architecture design must prove that time limit can be met.

WebSockets, streams, or long-lived sessions require separate rules for re-validation and termination. Rejecting new HTTP requests does not prove an already-open stream has lost permission to continue receiving data.

### 7.3. Account-change events

Events must be categorized by their impact on sessions:

| Event | Decision to include in requirements |
| --- | --- |
| Account locked due to incident | Scope of revoked sessions, blocking deadline, and refresh handling |
| Password change or reset | Which sessions are kept, which are invalidated, and whether it depends on auth type |
| MFA method change | Whether re-authentication, revocation, or notification to other sessions is required |
| Administrative privilege removal | When open sessions stop using old privileges |
| User removal from tenant | When permissions on that tenant lose validity |
| Suspected lost device | How the device is selected, revoked, and notified |
| Termination of employment | Who issues the command, integration with the account system, and execution evidence |

Do not lump everything into “log out on any info change”. For instance, changing a display name and revoking administrative privileges have different security impacts.

Revocation does not automatically reverse previously completed transactions. For operations already started but not yet committed, specify at which step authorization checks occur and whether re-evaluation is required before completion.

## 8. Concurrent sessions, tenants, and sensitive actions

### 8.1. Multi-session policy

A system may allow multiple devices or limit the number of sessions by account type. Requirements must specify:

- Whether “one session” is counted by credential, browser profile, device, or logical session.
- Whether reaching the limit rejects the new login or terminates an old session.
- Which session is selected for termination and how notifications work.
- How concurrent logins across multiple nodes are handled.
- How users view and revoke unrecognized sessions.

Two tabs in one browser typically share the same credential; tab count does not automatically equal session count. A client-declared device name is only informational, not a verified device identifier.

If the limit is two sessions, uncoordinated check-then-create operations across multiple nodes can allow exceeding the limit. The specification must require business-level consistency and explicitly state exceptions if delay is tolerated.

### 8.2. Selected tenant does not replace tenant authorization

Switching tenants is an access-context change. The server must verify that the user still belongs to the tenant and has permissions for resources in that tenant.

If a cookie holds a tenant selection shared across tabs, switching tenants in one tab can affect another tab. Requirements must decide whether tenant selection is scoped per request or per session and how to avoid operating in the wrong context.

Do not allow clients to send an arbitrary tenant ID to bypass authorization. Nor may session context retain revoked permissions indefinitely just because the user has not logged out.

### 8.3. Action-based re-authentication

A valid session may not have sufficient assurance for changing a recovery email, creating an access key, changing a beneficiary, or critical administrative actions.

Re-authentication requirements should describe:

1. Triggering actions.
2. Accepted authentication methods and assurance levels.
3. Maximum age of authentication evidence.
4. Post-authentication validity scope: single operation, group of operations, or entire session.
5. Binding to transaction details, if applicable.
6. Behavior on failure, timeout, or modification of operation content.

If a user authenticates to transfer an amount of money, and the client then changes the recipient before submission, the system must handle this according to the defined transaction-binding requirements. Do not assume every MFA form verifies the exact transaction content.

## 9. Requirements for distributed systems and failure scenarios

### 9.1. One policy must take effect at every enforcement point

A load balancer may route two consecutive requests to two different nodes. If session state is updated only in one node’s memory, logout may take effect in one place and not another.

Define:

- The authoritative state store and update mechanism.
- How long caches are allowed to retain decisions.
- Maximum latency for changes to take effect across the entire scope.
- How to detect when a node is using stale state.
- Behavior when a node restarts or recovers from an old backup.

Data recovery must not inadvertently resurrect revoked sessions. Recovery plans must account for revocation history, age limits, and post-incident state reconciliation.

### 9.2. There is no single answer for session system failures

Allowing all access to continue when sessions cannot be checked defeats security enforcement. Denying all access can also cause severe disruption.

Requirements should classify actions. For example:

- Privileged operations are denied when mandatory state cannot be verified.
- Certain low-risk read accesses may use cached verification results for an approved window.
- Cache must not be used past credential expiry or session age limits.
- Do not create new sessions or extend privileges merely because the verification system failed.

This is a risk- and availability-based choice that must be approved by the owner in the requirements. Do not let individual teams choose different behaviors independently during implementation.

### 9.3. Concurrent requests and refresh

Scenarios to clarify include requests arriving simultaneously with logout, two tabs refreshing concurrently, multiple requests updating activity simultaneously, or retries after the client fails to receive a response.

If refresh tokens are single-use, consuming a token and issuing a replacement must avoid creating multiple valid credential branches outside policy. Clients should also coordinate concurrent refreshes.

A refresh token reuse signal can result from theft or a legitimate retry. The design must specify how to distinguish them within its capabilities and the responsive action; unlimited reuse must not be accepted merely to avoid UI errors.

If a strict “single-use” policy is chosen, acceptance criteria must cover concurrent requests: only one consumption succeeds, remaining requests are handled according to rules, and no additional independent credential chains are created.

## 10. Illustrative requirement set and acceptance criteria

Suppose a financial administration portal selects a 15-minute idle timeout, an 8-hour maximum session age, a 5-minute recent-authentication window, and a maximum revocation propagation delay of 60 seconds. These are illustrative thresholds for this lesson; real systems must choose values based on risk and user journeys.

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| SR-01 | Create a privileged session only after completing all mandatory authentication steps | Stopping at an intermediate step cannot call APIs requiring an authenticated session |
| SR-02 | Upon successful login, the server issues a new credential and the pre-login credential cannot be used as an authenticated session | Reusing the old credential to call protected APIs is denied |
| SR-03 | Session credentials must not be exposed in URLs, logs, traces, error messages, or application-scoped artifacts | With a test credential, trigger success and error paths; collected outputs do not contain the credential value |
| SR-04 | Session expires after 15 minutes without policy-recognized activity | Requests at or after the expiry boundary are denied on all nodes; background polling does not extend the session per the chosen definition |
| SR-05 | Session expires absolutely 8 hours after origin, even if credentials are rotated or refreshed | Continuous activity and refreshes do not exceed session age; origin is not reset to bypass policy |
| SR-06 | Logging out the current session blocks all new requests using that session’s credentials within at most 60 seconds | Credentials copied before logout are unusable at all enforcement points after the limit |
| SR-07 | An incident-driven account lock stops creation, refresh, and usage of all account sessions within application scope after at most 60 seconds | Test across multiple devices, unexpired credentials, and nodes with warm caches |
| SR-08 | Removing administrative privileges takes effect on new requests within at most 60 seconds | Session may still access regular functions if permitted, but cannot use old administrative privileges |
| SR-09 | Changing a beneficiary requires authentication evidence meeting the specified level and aged no more than 5 minutes | Valid session with overly old evidence is prompted to re-authenticate; a newly refreshed token does not by itself satisfy this |
| SR-10 | When revocation status cannot be verified, administrative APIs are denied | Disruption to the verification path does not cause APIs to bypass the condition; errors are observed and logged |
| SR-11 | Limit two concurrent logical sessions for administrative accounts per published selection rules | Concurrent logins across multiple nodes do not exceed the limit beyond explicitly stated exceptions |
| SR-12 | All session creation, revocation, and expiration decisions have audit logs linkable to the session without containing the credential | From sample events, principal, scope, timestamp, and reason can be identified, without obtaining a usable credential |

SR-06 cannot be proven merely by observing the cookie disappear in the browser. SR-07 cannot be proven merely by observing the account status change in the database. Both must be verified at the point where access requests are received and decided.

If the architecture uses access tokens with a 10-minute lifetime and has no revocation-check path, it has not proven the 60-second blocking commitment. Either the design must be adjusted or the requirement must be amended through an explicit decision.

### Specification template for a requirement

~~~yaml
requirement_id: SR-06
subject: User’s current session
trigger: Server confirms a valid logout request
scope:
  - All application APIs accepting credentials belonging to that session
  - All processing nodes and decision caches within deployment scope
required_behavior: Reject new requests using credentials of the logged-out session
maximum_effect_delay_seconds: 60
credential_scope:
  - Active session identifier
  - Issued access credentials belonging to the same logical session
verification:
  - Record timestamp when server confirms logout
  - Send requests with credentials copied before logout to each node
  - Reconcile rejection timestamps and audit logs
separate_requirements:
  - Handling of long-lived connections
  - Logout scope at the identity provider
owner: Application team and identity platform team
~~~

This YAML snippet is an example of how to write a requirement, not a runtime configuration. Separating related requirements helps prevent the misconception that logging out one session automatically handles the entire SSO system or rolls back all already-running tasks.

## 11. From requirements to verification plan

Every requirement should have evidence matching what it asserts. Configuration checks can prove a value was set; they do not prove the entire distributed flow adheres to that value.

### 11.1. Success and rejection cases

For the same resource, test:

- No session.
- Valid session with permission.
- Valid session lacking permission.
- Session expired due to idle or absolute age.
- Session logged out or revoked.
- Valid session that has not met re-authentication.
- Session belonging to another user or tenant.

These cases distinguish session management flaws from authorization flaws. A successful response in the happy path does not prove the rejection cases are secure.

### 11.2. Time boundaries

If the requirement is expiration at boundary T, define how to test immediately before T, at T, and after T. The client’s clock is not the authoritative source for server expiration.

Example idle timeout verification timeline:

~~~text
09:00:00  Authentication succeeds
09:05:00  Most recent recognized activity
09:10:00  Background polling, not counted as activity under example policy
09:19:59  15-minute idle threshold not yet reached
09:20:00  New request must be rejected if no other valid activity occurred
~~~

If the request at 09:19:59 is a recognized activity, it will update the idle timestamp. Therefore, each boundary test case must control generated activity; do not run a sequence of requests and expect the old timestamp to remain unchanged.

### 11.3. Distribution and revocation latency

Include nodes with warm caches, newly started nodes, load balancer route changes, and permitted direct call paths in the test environment.

The measurement start point must be agreed upon—for instance, starting when the server confirms the logout request and ending when all enforcement points in scope reject new requests. Do not use the moment the user clicks the button if transmission and processing latency cannot be measured.

For sensitive transactions, add cases for requests arriving right near revocation time and actions spanning across that moment. Expected results must follow decision-point requirements, rather than assuming every in-flight operation must be aborted.

### 11.4. Minimum audit evidence

An event should include timestamp, event type, principal, a session reference unusable for authentication, origin, outcome, and reason. When needed, include tenant scope, revoking actor, correlation ID, and policy version.

Do not log raw session IDs or tokens merely for correlation convenience. Use a dedicated audit identifier or an appropriately protected reference mechanism.

Session, device, and network address data also require access and retention policies. Collecting more data does not make investigations more effective if event linkage or timestamp quality is lacking.

## 12. Easy-to-miswrite requirements

| Poor phrasing | What is missing | How to clarify |
| --- | --- | --- |
| Session must be secure | No verifiable behavior | Specify lifecycle, credentials, permissions, timeouts, and failure cases |
| Auto logout after 15 minutes | Unclear what 15 minutes counts from and which side logs out | Define activity, timestamps, and server-side rejection |
| Refresh so users are never kicked out | May defeat session age and re-authentication | Distinguish credential renewal from login limits |
| Logout by deleting cookie | Misses copied credentials | Require server deadline to stop accepting credentials |
| With MFA the session is always trustworthy | Ignores elapsed time and operation type | Define evidence age and eligible action scope |
| Limit to one device | Does not define device or session | State counting unit, identification signal, and concurrency handling |
| Token has role so skip permission lookup | Permissions may change after token issuance | Specify update latency and response mechanism |
| HttpOnly cookie so no XSS protection needed | Overstates what the attribute does | Keep XSS defenses and session-action controls |
| SSO logout means logging out all apps | Ignores boundaries and party capabilities | State exact scope, protocol, and achievable evidence |

A good requirement describes a mandatory outcome that teams can verify together. It may include technology constraints when genuinely necessary, but must not use technology names in place of acceptance criteria.

## 13. Applying this to designing a feature

Consider a feature to change a payout destination account on an administrative portal. The requirement set needs to cover the entire journey:

1. The user must have a valid session and permission to update the specific target object.
2. The session must satisfy idle and maximum-age policies.
3. The operation requires recent authentication evidence at the chosen assurance level.
4. Transaction data must be validated and bound according to defined confirmation requirements.
5. Privilege removal or session revocation must take effect within the committed deadline.
6. Requests concurrent with permission changes are handled per the specified decision point.
7. When systems checking mandatory conditions fail, the action is denied per policy.
8. Audit logs link principal, session, action, outcome, and reason without exposing credentials.
9. When a session expires, the UI supports legitimate workflow recovery without bypassing re-authentication.

These requirements connect session management with authentication, authorization, data protection, logging, and operations. The output must be clear enough for architects to select enforcement mechanisms, developers to handle state transitions properly, and verification teams to determine when requirements are met.
