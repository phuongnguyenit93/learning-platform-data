# Absolute timeout

## 1. Absolute session age limit

Absolute timeout is the maximum lifetime a session is permitted to exist, measured from a policy-defined origin timestamp. Once this limit is reached, ongoing user activity does not keep the session valid.

For example, an application sets a maximum session age of 8 hours. If a session starts at 08:00, it must expire at 16:00 under the defined timing semantics, even if the user keeps working, the client keeps sending requests, and access tokens are refreshed regularly.

The security objective is bounding the lifetime of an established trust relationship. If a credential is stolen or a session is kept alive through automation, an attacker cannot simply generate traffic to sustain that session indefinitely.

Absolute timeout does not prove the legitimate user is present and does not replace revocation upon incident detection. It provides a final policy ceiling for a session; other mechanisms may terminate the session sooner.

In security requirements design, four questions must be answered thoroughly:

1. Which session or trust context does the limit apply to?
2. At which event is the origin timestamp created, and may it change?
3. Which points must deny access upon expiration?
4. What conditions permit starting a new session?

Simply writing “session timeout = 8 hours” is insufficient for implementation and verification teams to share the same understanding.

## 2. Distinguishing from other timeout types

| Mechanism | Calculation baseline | Can activity extend it? | Purpose |
| --- | --- | --- | --- |
| Idle timeout | Most recent policy-recognized activity | Yes, per activity definition | Limit abandoned sessions |
| Absolute timeout | Origin of defined session | No, for that same session | Cap total session age |
| Access token expiry | Issuance time or expiration claim of the token | Old token does not self-extend; new tokens can be issued | Limit usage window of an access credential |
| Refresh token expiry | Token or refresh-chain milestone per policy | Design-dependent, must not exceed committed session limit | Limit ability to request new credentials |
| Recent authentication limit | Authentication event meeting required level | Changes only upon a recognized event | Precondition for sensitive actions |
| Session revocation | Invalidation event | Not a renewal mechanism | Early termination due to logout, lock, or incident |

A 10-minute access token lifetime does not mean the user must log in again after 10 minutes. If a refresh token continues issuing access tokens, the logical session can exist much longer.

Conversely, a 30-day refresh token does not permit a session to stay active for 30 days if policy requires an 8-hour absolute limit. The system must define how timeouts combine and enforce the resulting bound.

### When a session actually loses validity

For a session subject to multiple conditions, one can describe:

~~~text
A session remains valid when simultaneously:
- Not revoked.
- Inactivity limit not exceeded.
- Absolute limit not reached.
- Other mandatory conditions remain satisfied.
~~~

A session may expire earlier than its absolute limit due to idle timeout or account lock. Absolute timeout is a ceiling, not a guarantee that the session will definitely stay active for that entire span.

## 3. Identifying the right object and origin timestamp

### 3.1. A logical session is not identical to a single cookie or token

One logical session can encompass multiple consecutive access tokens, a chain of refresh tokens, and multiple cookie identifier rotations. Measuring age from the newest credential can accidentally turn an absolute limit into a sliding limit.

Distinguish:

- Credential value used in a request.
- Logical session identifier.
- Session start timestamp.
- Issuance timestamp of the current credential.
- Timestamp when the user authenticated to a specific level.

Example:

~~~text
08:00  User completes full authentication, creates session S
08:10  New access token issued for S
09:00  Cookie identifier of S rotated
12:00  Refresh token rotated
16:00  S reaches 8-hour maximum age
~~~

If the policy is 8 hours for session S, the operations at 08:10, 09:00, and 12:00 do not alter the 08:00 origin.

### 3.2. Origin timestamp must have clear semantics

A common choice is when the server confirms completion of required authentication and creates the authenticated session. However, systems may have multi-step logins, identity federation, or privilege elevation, so documentation must specify the exact event.

Do not take when the client opened a page, sent a request, or supplied a timestamp field as a trusted source to determine session age.

Example of a clear requirement:

> The origin timestamp of an application session is when the system confirms completion of mandatory authentication and creates the authenticated session. This timestamp does not change across any credential renewals of that same session.

If an anonymous session was created beforehand, specify that the authenticated session has its own origin. Do not let pre-login cart duration accidentally dictate login age unless that is an intentional policy choice.

### 3.3. When may a new origin be created?

Re-authentication meeting all requirements can create a new session with a new absolute lifetime. This is an explicit behavior, not implicitly extending the same session.

Requirements should describe:

- Which credentials must be verified.
- Which event counts as qualifying fresh authentication.
- Whether the old session is terminated or managed independently.
- How audit history links across sessions.
- How permissions and tenants are re-evaluated.

A refresh, rotation, or session ID change does not by itself prove the user just re-authenticated.

Step-up authentication for a sensitive action also does not by default reset the age of the entire session. If it is intended to initiate a new session, specify the exact scope and required assurance level rather than inferring it from any successful MFA step.

## 4. Timing model and invariants

Notation:

- T0: session origin timestamp.
- L: maximum absolute lifetime.
- D: absolute expiration timestamp.
- N: server timestamp used to decide a request.

~~~text
D = T0 + L

If N >= D:
    session is no longer accepted
~~~

In this example, the valid interval runs from T0 up to before D; right at D it is already expired. Choice of comparison operator must be uniform between credential issuers and verifiers.

Key invariants:

1. T0 is not updated by ordinary requests.
2. Rotation and refresh do not increase D for the same session.
3. New credentials do not grant access after D.
4. Clients cannot self-declare D to extend a session.
5. Deleting session records is merely data cleanup, not the sole way to detect expiry.
6. An expired session must not be revived by last-activity updates or restoring stale state.

### Combining with idle timeout

If idle timeout is I and last activity timestamp is A:

~~~text
idleDeadline = A + I
absoluteDeadline = T0 + L
effectiveDeadline = min(idleDeadline, absoluteDeadline)
~~~

Recognized activity can advance `idleDeadline`. It does not change `absoluteDeadline`.

For example, a session starts at 08:00 with an 8-hour max age and 15-minute idle timeout. The user has activity at 15:55; `idleDeadline` might be 16:10, yet `effectiveDeadline` remains no later than 16:00.

### Time source

Time displayed in the browser serves user experience, not server authorization decisions. Users changing time zones or device clocks must not extend sessions.

In multi-node systems, specify the time source, acceptable skew bounds, and response if skew exceeds thresholds. Timestamps may be stored in a unified absolute time representation to avoid time-zone or daylight-saving ambiguity.

Avoid stating policies as “until end of day” if the actual goal is “after 8 hours”. Those two produce different session ages depending on login hour and how day boundaries are defined.

Timers must also be designed not to extend deadlines when system clocks adjust or processes restart. Requirements state the property to guarantee; design selects the appropriate coordination of clocks and persistent timestamps.

## 5. Ensuring refresh and rotation do not exceed the ceiling

### 5.1. Capping new credential lifetimes

Suppose an access token has target lifetime V. One way to express the issuance constraint is:

~~~text
newAccessTokenExpiry <= min(N + V, D)
~~~

If a session has only 2 minutes remaining and access tokens normally live 10 minutes, the new token must not allow access 10 minutes past D.

Designs may choose not to issue tokens when remaining time is too short for meaningful use. In that case, return a status requiring re-authentication per policy rather than shifting D.

Resource checkpoints must still verify mandatory conditions. A validly signed token does not prove the issuer applied the session-age ceiling correctly.

### 5.2. Refresh token rotation

When a refresh token is rotated, the new token still belongs to the logical session or login chain with a defined origin. If every rotation sets a new expiry from the current time without a shared ceiling, a refresh chain can extend indefinitely.

Requirements must enforce limits across:

- The access-token request path.
- Replacement refresh-token issuance paths.
- Credential acceptance paths at protected resources.
- Any APIs or re-issuance flows capable of producing equivalent credentials.

Do not check only the primary refresh flow while overlooking “continue session” endpoints or automatic re-login via long-lived cookies.

### 5.3. Cookie expiry and server deadlines

Browser cookie expiry assists client-side credential management, yet the server must still reject expired sessions. Clients can retain or send credential copies by other means.

Similarly, a session cleanup job running every 5 minutes is no justification for accepting a session up to 5 extra minutes. If the requirement is expiration at D, request-handling paths must check the deadline even if the record has not been deleted.

### 5.4. Clock skew tolerance must not become a hidden extension

Some credential verification mechanisms allow clock skew tolerance. If tokens are accepted past the expiry recorded inside the token, assess its impact on the session ceiling.

Do not simultaneously claim “no request is accepted after D” while permitting checkpoints to ignore D for an undisclosed window.

D can be checked separately with strict semantics or skew bounds can be stated explicitly in the timing policy. What matters is that requirements and measurements reflect the actual committed behavior.

## 6. Federated login and “remember me” mechanisms

An application may expire its own session while the identity provider still holds an active login session. If the application immediately mints a new session from that state, the user may not undergo a fresh authentication event.

Distinguish two goals:

- Limiting the lifetime of each individual application session.
- Limiting elapsed time since the user authenticated at the required assurance level.

A system needing only the first goal may allow creating a new application session from the identity provider’s session, if approved by policy. But if the goal is mandatory fresh authentication after 8 hours, creating a new application cookie is not enough.

Requirements must specify:

1. Which authentication timestamp is accepted from the identity provider.
2. How the origin and integrity of that fact are ensured.
3. Maximum age of the authentication fact.
4. Conditions requiring the user to re-authenticate.
5. Behavior if the provider does not supply sufficient evidence.

A client sending a parameter requesting fresh authentication does not prove fresh authentication occurred. The relying party must verify the result per its protocol and policy.

“Remember me” cookies require similar rules. If a long-lived cookie automatically creates a new session after the old session expires, evaluate whether that satisfies re-authentication goals or circumvents them.

In a system with strict authentication-age requirements, a remember-me cookie may identify the account or assist login UX while still requiring the necessary credentials before re-granting access.

## 7. Architectural enforcement points

### 7.1. Stateful server-side sessions

With opaque session identifiers, server-side records can hold origin timestamp, absolute deadline, last activity time, and revocation status.

Time attributes must be protected from out-of-policy updates. Do not allow a “session update” API to alter the origin timestamp using client-supplied values.

Readers of the record must check expiration on the actual access path. A record still present in cache or database does not mean the session remains valid.

### 7.2. Locally verified tokens

A token containing expiry and session metadata can let receivers check limits without querying state on every request. This does not eliminate requirements to control the origin timestamp, renewal lifetimes, and separate revocation policies.

If the design relies on tokens expiring no later than D, prove:

- Every issuance path enforces the ceiling.
- Tokens cannot have their expiry altered or be rebound to another session.
- Every receiver checks the right conditions.
- Clock skew tolerance does not exceed commitments.
- Sessions are not silently recreated to extend the same trust chain.

Absolute timeout does not mandate a single state-storage architecture. The requirement is the security outcome; centralized state, token checks, or a hybrid must have evidence of compliance.

### 7.3. Gateways and backends

If a gateway enforces timeout, determine whether the backend can be called via another route. An internal path bypassing the gateway can become a control-evasion path.

Backends may trust forwarded session context only via a protected mechanism. A client-asserted “session unexpired” header is not evidence.

If multiple cache layers cache authentication decisions, each layer must respect the unexceedable deadline. Long-TTL caches must not turn a “valid before D” decision into “valid after D”.

### 7.4. Restarts and recovery

The origin timestamp must not reset to when a node starts up or restores a record. Otherwise, restarts can grant old sessions a fresh maximum lifetime.

When the origin or required validity cannot be obtained or verified, do not invent a new origin to continue the session. Behavior may be prompting re-login or denying per failure policy.

Restoring from backups must also preserve time semantics. A session present in an old snapshot that is now expired must still be rejected.

### 7.5. Root sessions and elevated-privilege contexts

If a user has a regular session and a short-lived administrative context, two limits may apply:

~~~text
parentDeadline = absolute deadline of the root session
privilegeDeadline = elevation timestamp + special privilege lifetime

effectivePrivilegeDeadline = min(parentDeadline, privilegeDeadline)
~~~

This combination fits when special privileges depend on the same root session. If a full authentication flow creates an independent administrative session, policy must describe it as a new trust relationship and manage its lifecycle separately.

Do not use an elevation step to silently reset the root session’s age while documentation claims origin age is immutable.

## 8. In-flight requests and long-lived connections

### 8.1. Permission to start vs. permission to continue

A request might be accepted at 15:59:59 and finish processing at 16:00:03 when the deadline is 16:00. No single default suits every business process.

Specify at which points requirements apply:

- Upon receiving and authenticating the request.
- Before executing a sensitive action.
- Before committing a change.
- Throughout continuous data streaming.

If policy only requires rejecting new requests after D, requests already admitted before D may finish per transaction policy. If stricter requirements apply, re-check or use an appropriate termination mechanism.

Do not assume session expiration must roll back all already-completed transactions. Cancellation capability and transaction integrity are separate requirements that must coordinate.

### 8.2. WebSockets, streams, and long-lived connections

An initially authenticated connection can outlive the session age. If checked only at handshake, the system may keep sending data after D.

Requirements must state:

- Whether to close the connection at the deadline.
- Whether to stop accepting or processing new messages after the deadline.
- Whether to stop pushing protected data.
- Maximum permitted latency.
- How a new connection is established after re-authentication.

A UI message saying “session expired” does not prove server connections stopped access.

### 8.3. Asynchronous jobs

A task may be submitted while a session is valid and run later. Decide whether the job executes under service permissions, delegated permissions from submission time, or permissions re-checked at execution time.

Do not drop raw session credentials into a queue so a job continues impersonating the user’s session past the deadline. Job delegation requirements need their own scope, lifetime, and audit.

User session lifetime and approved job lifetime may differ; differences must be explicitly stated rather than acting as an uncontrolled bypass.

## 9. Illustrative requirement set

Suppose an application chooses an 8-hour absolute lifetime, with origin at completion of mandatory authentication, and requires qualifying fresh authentication before starting the next session. These thresholds serve as examples only, not mandatory lifetimes for all systems.

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| AT-01 | Every authenticated session has an origin timestamp and absolute deadline determined from a trusted source | No sessions created without a deadline; modifying client data cannot extend the deadline |
| AT-02 | The same session must not change its origin timestamp due to regular requests, polling, refreshes, or rotations | After activity sequences and credential changes, origin and deadline remain unchanged |
| AT-03 | Every new request to protected APIs at or after the deadline is rejected per the defined timing model | Requests before, at, and after the deadline yield expected results across all enforcement points |
| AT-04 | Newly issued access tokens and refresh tokens must not permit access past the session deadline | Requesting credentials near deadline grants no power past ceiling; after deadline no renewals issue for old session |
| AT-05 | Application session expiry must not silently bypass fresh-authentication requirements via SSO or remember-me cookies | Recreating cookies from old login state is insufficient without policy-compliant fresh auth evidence |
| AT-06 | Node restarts, route changes, and state recovery must not increase session age | Sessions retain the same deadline across nodes and restarts; expired sessions remain rejected |
| AT-07 | Caches must not retain allow decisions past the absolute deadline | Caches warmed just before deadline do not admit new requests afterward |
| AT-08 | Continuous data-streaming connections must stop delivering protected data within the approved limit after D | Measured on connections open before D; do not test only new connection handshakes |
| AT-09 | Clients warn ahead of deadline when feasible, yet hold no authority to alter the deadline | Changing clocks, disabling JavaScript, or dismissing warnings does not extend server rights |
| AT-10 | Audit logs correlate expiration events with the logical session without recording raw credentials | Origin, deadline, decision time, enforcement point, and rejection reason can be investigated via audit reference |

AT-08 needs a concrete threshold in implementation specs—such as at most 5 seconds for a risk-assessed stream type. Do not leave “within the approved limit” as the final requirement without locking down a duration and owner.

If AT-03 requires blocking new requests right at D under the server timing model, AT-08 can define a separate limit for ending streams. The two scopes must stay separate; do not use stream delay to permit new requests past D.

### Detailed specification template

~~~yaml
requirement_id: AT-03
subject: Authenticated application session
scope:
  - All protected application APIs
  - All nodes, gateways, and permitted access paths
origin_event: Server confirms completion of mandatory authentication
maximum_session_age_seconds: 28800
deadline_rule: origin_time + maximum_session_age_seconds
expiry_boundary: request_decision_time >= deadline
origin_may_change_on:
  - Does not change for the same logical session
required_behavior: Reject new requests from sessions that have reached the deadline
refresh_effect: Does not reset origin_time or extend deadline
verification:
  - Maintain continuous activity in a verification environment
  - Issue and rotate credentials close to the deadline
  - Test before, at, and after the deadline
  - Repeat across all enforcement points in scope
owner: Application team and identity platform
~~~

This is a requirement content template, not a library config. Specifications must also finalize the timing model, skew thresholds, and failure handling suited to the real system.

## 10. Example of a session from creation to expiration

Consider session S starting at 08:00, with an 8-hour maximum age, 15-minute idle timeout, and access tokens with a 10-minute target lifetime.

| Time | Event | Outcome per policy |
| --- | --- | --- |
| 08:00 | Authentication succeeds | Create S with D = 16:00 |
| 10:00 | Credential rotation | Credential changes; T0 and D of S stay unchanged |
| 15:55 | Refresh succeeds | New access credential must not exceed D |
| 15:59 | Valid activity | Idle deadline can advance, but D stays 16:00 |
| 16:00 | New request using credential of S | Rejected because absolute age reached |
| 16:01 | Attempt to refresh S | No renewal granted to continue S |
| 16:02 | Attempt to auto-create new session from overly old auth evidence | Fails example’s fresh-authentication requirement |
| 16:03 | Complete qualifying fresh authentication | Can create new session per policy with a new origin |

The critical point is not when a token was issued near 16:00 or how many times the user clicked. Decisions depend on the relationship between the request, the logical session, and the protected deadline.

A buggy client may still hold S’s credential in memory. That must not cause the server to continue accepting S.

## 11. Risk-based verification plan

### 11.1. Independent boundary cases

For deadline D, test decisions at D minus a small delta, exactly D, and after D. In verification, time can be controlled via mechanisms designed for test environments; one need not wait a full 8 hours for every case.

If testing idle timeout simultaneously, a test request right before D can update activity. Isolate cases or control activity so idle effects are not confused with absolute timeout.

Do not adjust the client clock and conclude the server respects session age. Verify that decision points use trusted time.

### 11.2. Continuous renewal chain

Create a session, generate regular activity, and refresh or rotate multiple times before D. Verify:

- The deadline of the same session does not slide.
- New tokens near D do not exceed the ceiling.
- All re-issuance paths enforce the same limit.
- Refreshes after D are rejected.
- Rotating session identifiers does not break the link to the origin timestamp.

This case catches bugs often missed when testing only expiration of a single standalone token.

### 11.3. Evasion paths through other states

Test SSO, remember-me cookies, tenant switching, privilege elevation, opening new tabs, and restarting client apps. If those actions are not qualifying fresh authentications, they must not extend the same trust chain under the policy being verified.

If the system intentionally permits a type of fresh authentication to start a new session, verify that exact condition rather than forbidding all new sessions after D.

### 11.4. Distribution, failures, and recovery

Include cases for:

- Request before D through node A, request after D through node B.
- Cache warmed immediately before D.
- Node restarted after D with session data still present.
- Restoring session records from an old snapshot.
- Required state sources or time feeds unavailable.
- Node clocks skewed inside and outside defined bounds.
- Client resending old credentials after seeing an expired UI.

The goal is proving enforcement points do not manufacture extra session lifetime during operational changes.

### 11.5. Actions spanning across the deadline

Test separately requests admitted before D that commit after D, open streams, and queued jobs. Expected outcomes must follow each action type’s contract.

Do not treat a stream continuing to send data as valid merely because the stream-opening request happened before D, if requirements bounded data delivery to D or a specific threshold past D.

## 12. User experience on age expiration

Clients may receive the expiry timestamp as appropriate to warn, show a countdown, or prepare draft saving. Displayed facts must not become the authority deciding permissions.

An appropriate flow may include:

1. Warn before deadline if the client is active.
2. Support draft saving per data policy.
3. Upon expiration, halt privileged actions and prompt re-authentication.
4. After fresh authentication, re-verify permissions before restoring screens or submitting actions.
5. Do not auto-replay a sensitive operation merely because a new session was created.

Saving drafts to the server also requires a valid session or a separate permitted mechanism. Do not assume all data can continue saving after a session expires.

If a system has a “grace period”, define what rights it carries. A window allowing only showing a message or saving locally does not mean extending access rights. If that window still permits protected APIs, it is effectively part of access lifetime and must be reflected in requirements.

## 13. Audit and operations

An expiration event should link to an audit session identifier, principal, origin, deadline, decision time, enforcement point, and rejection reason.

Do not log access tokens, refresh tokens, or session IDs usable directly for authentication. Use a dedicated audit identifier or appropriately protected reference.

Useful metrics include age-expired session counts, refreshes rejected for hitting the ceiling, and the rate of users prompted to re-authenticate mid-task. These metrics help evaluate UX and misconfigurations, yet are not reasons to automatically extend session lifetimes.

When changing maximum age policies, define impacts on existing sessions. For instance, reducing from 8 hours to 4 hours: does it apply immediately to old sessions, at next check, or only to newly created sessions? The decision must be specified, with an owner and deployment evidence.

If sessions are extending outside policy, investigate credential-issuance paths, origin resets, caches, and federated login flows. Fixing only the UI countdown timer does not address the root cause.

## 14. Common design mistakes

| Mistake | Why it fails absolute timeout |
| --- | --- |
| Resetting start time on every request | Turns absolute age into a sliding limit |
| Measuring age from the newest access token | Continuous refreshes prevent the session from reaching max age |
| Setting only cookie expiry | Credential copies can still be sent to the server |
| Removing sessions only via periodic cleanup jobs | Expired sessions can be accepted before the next cleanup run |
| Granting new tokens full default lifetime close to D | Credentials can permit access past the ceiling |
| Resetting origin on node restart | Operational events extend session age |
| Auto-creating new sessions from SSO without checking auth-age goals | Can bypass fresh-authentication requirements |
| Checking only at connection open | Streams or long connections keep privileges beyond deadline |
| Calling extra access time a “grace period” without documenting it in policy | Committed session age disagrees with actual access privileges |

Absolute timeout must be specified as an invariant of a clearly defined trust relationship, then enforced end-to-end from credential issuance to consumption points. Only when origin, scope, and measurement are clear can requirements link cleanly to risk and system-wide acceptance criteria.
