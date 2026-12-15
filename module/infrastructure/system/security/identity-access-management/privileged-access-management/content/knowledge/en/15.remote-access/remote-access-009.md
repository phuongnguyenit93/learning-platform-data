# Remote Access Time Window

## 1. What problem does a time window solve?

A vendor permitted to fix a server on Thursday night does not mean they are permitted to connect at every moment of the week. In Privileged Access Management (PAM), access rights must be tied to a specific identity, resource, action, reason, and time.

A **remote access time window** is the time interval during which a subject is allowed to initiate or continue remote access activities under a defined policy. The policy must state clearly what happens at the start and end of that interval; merely putting an expiration hour on an approval request is insufficient.

For example: a vendor engineer is allowed to repair a service from 22:00 to 00:00, through the PAM portal, on two designated servers, using a role sufficient only for the work. After 00:00, the engineer cannot open new sessions, resume old sessions, or use received credentials to connect directly.

This lesson helps you:

- Distinguish access-granting windows from session duration, inactivity timeouts, and authentication freshness.
- Design access windows with clear boundaries, handling timezones and shifts crossing midnight.
- Bind requests, approvals, temporary rights, sessions, and credentials to the same time limit.
- Handle extensions, disconnects, infrastructure failures, and emergency access.
- Build evidence proving rights actually lost effect.

Time windows complement least privilege, JIT, and JEA. They do not replace resource limits, allowed commands, strong authentication, or session monitoring.

## 2. Time types commonly confused

| Concept | Question answered | Illustrative example |
|---|---|---|
| Approved access window | During which interval is access permitted? | 22:00–00:00 for a maintenance request |
| Temporary entitlement lifetime | Until when do permissions on the target system exist? | Temporary admin membership expires at 00:00 |
| Maximum session duration | How long can one session exist from creation? | Maximum 45 minutes per session |
| Idle timeout | After how long without valid activity is a session closed? | 10 minutes of inactivity |
| Credential or lease lifetime | Until when can a secret, certificate, or lease be used? | Temporary credential expires after 15 minutes |
| Authentication freshness | How recently did the user strongly authenticate? | Require fresh auth step when opening sensitive sessions |
| Evidence retention period | How long are logs and recordings kept? | Per organizational retention policy |

Values in the table are examples, not standard configurations for every system.

Suppose an approved window ends at 00:00 and the user opens a session at 23:50. With a 45-minute session cap, this session **must not** persist until 00:35. Its validity limit must be capped at 00:00, or earlier if another condition expires.

Idle timeout also does not replace an absolute limit. Someone can generate continuous activity to avoid idle timeout; that activity must not extend rights past window expiry. Conversely, TCP keepalives show only that a connection is alive, not valid business activity.

Further distinguish:

- **Session-open deadline:** after this time, new connections are disallowed.
- **Activity deadline:** already-open sessions can no longer perform privileged actions after this time.
- **Revocation completion deadline:** latest point by which enforcement points have disabled related rights, sessions, and access paths per operational commitment.

If an organization checks only the session-open deadline, a session created just before expiry can live for many more hours. Policy must separately describe handling of active sessions.

## 3. Policy model: from work schedule to effective rights

### 3.1. Recurring windows are not unconditional approvals

A schedule "Monday to Friday, 08:00–18:00" describes when access may be considered. It does not automatically give all employees administrative rights across that entire span.

A valid decision still checks:

1. Identity and account status.
2. Requested resource, role, and action.
3. Valid ticket or business justification.
4. Authorized and properly scoped approval.
5. Device, network, authentication, and risk conditions per policy.
6. Currently applicable time bounds.

Deny rules or revocation decisions must take effect per defined policy precedence. Never let a broad allowance schedule accidentally override an incident-driven revocation order.

### 3.2. Intersection of applicable bounds

For an access grant, the effective interval can be expressed as:

~~~text
effective_start = max(
    requested_start,
    approved_start,
    applicable_business_window_start
)

effective_end = min(
    requested_end,
    approved_end,
    applicable_business_window_end,
    entitlement_expiry,
    ticket_expiry
)

Permit granting access only when:
    effective_start < effective_end
    and effective_start <= now < effective_end
    and all non-temporal conditions are valid
~~~

Include in the formula only bounds that actually apply to that request type. If multiple disjoint schedules exist, the system must compute the interval matching each grant; never combine the start of one schedule with the end of another to form a wider span.

When issuing a session or temporary credential:

~~~text
session_expires_at = min(
    effective_end,
    issued_at + maximum_session_duration
)

credential_expires_at = min(
    effective_end,
    credential_issued_at + maximum_credential_lifetime
)
~~~

The second formula applies when the credential type supports real expiration. With static passwords, an `expires_at` field in the PAM database does not automatically make the target system reject that password. A mechanism to revoke or change the credential on the target and verify the outcome is needed.

Each session, lease, and temporary right should reference the same request ID and approval version. This forms the basis for tracing extensions or revocations.

### 3.3. Using half-open intervals

A testable convention is **[start, end)**:

- Exactly at `start`: access may be granted if all other conditions pass.
- Before `end`: policy and revocation status must still be checked.
- At `end` and after `end`: starting or continuing privileged actions under the old window is no longer allowed.

This convention avoids two shifts both treating a boundary second as belonging to them. Practical clock resolution, clock skew, and enforcement latency still require management; mathematical notation does not create instant disconnection across all components.

## 4. Timezones, overnight schedules, and system clocks

### 4.1. Store absolute instants, preserve display context

For one-time requests, store start and end timestamps as absolute instants, typically represented in UTC. Also preserve the timezone used by the requester to support review and explanation.

Example of a maintenance schedule in Vietnam:

~~~text
Request timezone: Asia/Ho_Chi_Minh

Display start: 2026-12-10T22:00:00+07:00
Display end:   2026-12-11T00:00:00+07:00

UTC start:     2026-12-10T15:00:00Z
UTC end:       2026-12-10T17:00:00Z
~~~

Do not store only "22:00–00:00" and guess the end date. Approval interfaces must show full dates, timezone, and duration.

For recurring schedules, retain rule-based timezone names, such as IANA zone names, rather than only a fixed UTC offset. In regions with daylight saving transitions, the same local hour can be skipped or occur twice. Policy must define handling or require explicit instant selection; never silently expand privileges.

### 4.2. Defining overnight shifts

A schedule from 22:00 Thursday to 02:00 Friday must be represented as one continuous interval with an end date. Also define which timezone governs holiday calendars, change freezes, and resource maintenance windows.

If an approver is in another country, the interface should show both their local time and the instant in the request's timezone. Changing display formatting must not alter the approved absolute instants.

### 4.3. Do not trust user device clocks

Authorization decisions must rely on time from managed infrastructure. Changing a laptop clock or editing time parameters in a request must not extend privileges.

Necessary checkpoints:

- Synchronize time and monitor skew across control plane, gateway, vault, and target systems.
- Use absolute wall time for business schedules; use monotonic timers where appropriate to measure internal durations.
- Have handling rules when clocks jump or skew exceeds acceptable thresholds.
- Re-evaluate validity limits on service restart rather than restarting the full original TTL.
- Clearly define time-verification tolerance, avoiding turning tolerance into an unintended grace extension.

If the system cannot reliably determine that rights remain valid, it should not issue new or extended privileged rights.

## 5. Time-controlled access flow

A reference flow includes request, approval, short-lived issuance, enforcement, and revocation:

~~~mermaid
flowchart TD
    A[Request resource, privileges, reason, and time] --> B[Approve scope and window]
    B --> C[Evaluate conditions at connect time]
    C --> D{Within window and still valid?}
    D -- No --> E[Deny and log reason]
    D -- Yes --> F[Issue session or lease capped by final deadline]
    F --> G[Monitor time, revocation, and risk conditions]
    G --> H{Expired or revoked?}
    H -- Not yet --> G
    H -- Yes --> I[Block new operations; end rights and sessions per policy]
    I --> J[Verify at enforcement points and store evidence]
~~~

### 5.1. Before opening the window

Pre-approval does not mean pre-granting rights. With JIT, requests can be prepared while entitlements or leases activate only when the user actually accesses within the allowed interval.

Handle late approvals. If a 22:00–23:00 request is approved at 22:30, remaining rights are only the valid intersection; do not shift the end time to 23:30. If past 23:00, the old request has no remaining valid interval to activate.

### 5.2. When opening a session

At connection time, the gateway or enforcement point must re-check current state. A once-valid approval may have been revoked or the account locked.

Sessions should bind to:

- Operator identity, even when target systems use a shared technical account.
- Request, ticket, approver, and policy version.
- Resource, role, allowed command or task scope.
- Issue timestamp and calculated deadline.
- Lease status or identifier to support revocation.

Do not let users supply a larger TTL via connection parameters without server-side checking and capping.

### 5.3. During an active session

Systems must combine expiry checks at enforcement points with revocation signals. A scheduled control-plane timer job can lag; it should not be the sole safeguard.

For example, the gateway checks permissions before sensitive operations when the protocol permits and applies the hard cap to the session. For protocols without per-command inspection, the gateway needs a mechanism to close the channel at expiry and separately control activities that can continue on the target.

When using self-contained tokens, a valid signature proves only that a trusted issuer minted the token and it has not been tampered with. It does not guarantee approval has not been revoked since issuance. Designs must define how to combine short token lifetimes, status checks, or revocation signals depending on architecture.

### 5.4. At expiration time

Expiration procedures must cover relevant layers:

| Layer | Action to define | What must be verified |
|---|---|---|
| PAM portal or bastion | Reject new sessions; close or restrict expired sessions per policy | New connections and reconnects cannot pass |
| Target entitlement | Remove temporary role, membership, or rights | Effective permissions are gone |
| Credentials | Revoke lease, certificate, or rotate secret per credential type | Old credentials no longer work on in-scope access paths |
| Target session | Handle lingering login tokens or application sessions | Old sessions do not retain privileges against policy |
| Running tasks | Apply separate process for long-running tasks | Do not confuse network disconnect with stopping all tasks |
| Evidence | Record timestamps and outcomes per step | Able to prove revocation completed or detect failures |

Removing a member from a group does not necessarily invalidate already-issued logon tokens immediately. Similarly, changing a password does not necessarily close authenticated sessions. Test the specific behavior of target systems.

For interactive human PAM, prefer not disclosing credentials when possible. If secrets were handed out, revoking gateway sessions alone does not control all copies of those secrets.

## 6. Window expiry does not mean all work stopped

Someone can create a background job, schedule a delayed run, or kick off a deployment before the window ends. Closing an SSH or RDP session does not prove those jobs stopped.

Therefore separate two scopes:

**Human interactive rights:** must end per the approved window, including reopening sessions or continuing use of temporary entitlements.

**Task execution rights:** must have a separate policy covering executing subject, scope, duration, cancellation mechanism, auditing, and error handling. If a task is allowed to continue, that decision must appear explicitly in the approval and must not rely on leftover personal credentials.

For changes risky to interrupt mid-flight, such as a data migration step:

- Estimate duration and safe stopping points before starting.
- Do not start a new step if remaining time does not meet operational conditions.
- Separate human orchestration rights from automated system execution identities.
- Define who monitors, cancels, or recovers if expected duration is exceeded.
- Record task continuation exceptions separately rather than silently extending interactive admin rights.

Do not automatically assume every process must be killed at expiry. Stopping approaches must satisfy both privilege revocation and system integrity. This must be designed up front, not decided ad hoc with seconds left.

## 7. Illustrative configuration and evaluation rules

The following configuration is a data model for design discussion, not syntax for a specific PAM product:

~~~yaml
access_request:
  id: "PAM-REQ-2048"
  principal: "vendor-engineer-17"
  target_group: "payments-maintenance"
  role: "diagnose-and-restart-service"
  ticket: "CHG-2048"
  schedule:
    timezone: "Asia/Ho_Chi_Minh"
    start_at: "2026-12-10T15:00:00Z"
    end_at: "2026-12-10T17:00:00Z"
    interval_semantics: "start-inclusive-end-exclusive"
  limits:
    maximum_session_minutes: 45
    idle_timeout_minutes: 10
    maximum_credential_minutes: 15
  expiry:
    deny_new_sessions: true
    require_active_session_enforcement: true
    revoke_temporary_entitlement: true
    revoke_or_rotate_credential: true
  extension:
    requires_new_approval_version: true
    automatic_extension: false
~~~

Duration values must match risk and operational capability. They cannot compensate for overly broad roles or direct access paths bypassing PAM.

Pseudocode checking a request to open or continue a session:

~~~text
authorize(request, trusted_now):
    state = load_current_authorization_state(request.id)

    if state is unavailable:
        deny("AUTHORIZATION_STATE_UNAVAILABLE")

    if state.revoked or not state.approved:
        deny("APPROVAL_NOT_ACTIVE")

    if trusted_now < state.effective_start:
        deny("WINDOW_NOT_STARTED")

    if trusted_now >= state.effective_end:
        deny("WINDOW_EXPIRED")

    if not identity_target_action_and_context_match(request, state):
        deny("SCOPE_OR_CONTEXT_MISMATCH")

    expiry = min(
        state.effective_end,
        trusted_now + policy.maximum_session_duration
    )

    issue_bounded_session(
        approval_version = state.approval_version,
        expires_at = expiry
    )
~~~

Pseudocode describes logical decisions, not a complete implementation. In distributed systems, address race windows between checking and issuing sessions: bind decisions to state versions, re-check at enforcement points where needed, and ensure revocation commands cover newly issued sessions.

Renewal must be a fresh decision based on current state. "Refresh token succeeded" or "connection is still alive" must not automatically push the final deadline past `effective_end`.

## 8. Extensions and emergency access

### 8.1. An extension is a privilege change

Users can be warned before expiry to save work, assess remaining steps, and request an extension. Warnings only aid operations; they do not alter rights themselves.

An extension request should record:

- Reason and unfinished portion of work.
- New end timestamp, resource scope, and rights to retain.
- Approver and additional conditions if any.
- Risk assessment outcome at extension time.
- Link to old approval and new version.

If an extension request is pending approval when the window expires, old rights must still expire. Once approved, the system grants access only for the newly valid interval. Do not infer that a "pending" status permits continuation.

Existing sessions may receive a new deadline only when the enforcement mechanism supports controlled updates and logs the decision. If unsupported, require a new session per procedure. Do not alter clocks or directly edit `expiry` fields in operational databases to bypass approval.

### 8.2. Break-glass remains time-bounded

Emergencies may require access outside normal schedules, yet must traverse a dedicated policy branch:

- Define who can activate and how.
- Bound resources, privileges, and duration.
- Apply authentication, notifications, and monitoring suited to the scenario.
- Record reason, incident identifier, and usage evidence.
- Revoke, handle credentials, and perform post-incident review.

Emergency procedures must prepare for cases where some PAM components are unavailable. That does not mean maintaining a permanent admin account without managing its usage and expiration.

## 9. Infrastructure failures and paths bypassing windows

### 9.1. Control plane loses connectivity

Rules should be defined in advance:

- Do not issue new access or extensions when required state cannot be verified.
- Existing sessions must hold a locally verified expiry and not self-extend.
- If early revocation is needed, the design must state connectivity dependencies and maximum acceptable revocation latency.
- Upon exceeding status-check timeouts or losing clock reliability, apply defined behavior and log evidence.

Short leases cap lifetime when the control channel is lost, yet lease length must match revocation commitments. One cannot simultaneously allow very long offline sessions and claim all revocation orders take effect immediately.

### 9.2. Revocation service failure or gateway restart

Expiration must recover from durable state. After restarting, a gateway must not treat an old session as a new session and re-issue the full duration.

Revocation workflows should be idempotent: retrying removal of an already-deleted entitlement must not create privileges or corrupt state. If a step fails, perform bounded retries, alert, and track to a deterministic outcome.

Do not mark "revoked" merely because a message was queued. Distinguish revocation request time, enforcement-point receipt time, and verification completion time.

### 9.3. Direct access paths

Windows at the PAM portal are incomplete if users can still connect directly using VPN, SSH keys, API tokens, or old passwords.

Check access paths related to managed resources:

- Do network and accounts force administrative sessions through controlled paths?
- Are there unmanaged long-lived credentials or keys?
- Are application tokens or login sessions still valid after the window closes?
- Do reconnects and session resumes re-evaluate current authorization?
- Are vendor accounts with ended contracts blocked independently of access schedules?

A time window is meaningful only when enforcement points and in-scope access paths actually apply it.

## 10. Audit evidence and monitoring

A good evidence chain answers: who requested, who approved, what was permitted, from when until when, what was executed, and when rights actually ended.

Useful fields include:

| Group | Suggested data |
|---|---|
| Correlation | Request ID, approval version, ticket ID, session ID, entitlement or lease ID |
| Identity and scope | User, vendor organization if applicable, resource, role, action |
| Timing | Requested interval, approved interval, effective interval, issue and expiry timestamps |
| Decision | Allow or deny, reason, policy version, enforcement point |
| Changes | Extensions, early revocations, break-glass, decision maker, and reason |
| Revocation results | Request, receipt, enforcement, and verification timestamps; errors or retries |
| Activity | Log references or session recordings per access permissions and retention policy |

Do not put passwords, private keys, or reusable tokens into logs. Session recordings may contain sensitive data and therefore need access control, integrity protection, and appropriate retention.

Signals warranting investigation:

- Privileged sessions remaining active past committed enforcement deadlines.
- Entitlement or credential usage after request expiration.
- Failed, backlogged, or unconfirmed target-side revocations.
- Clock skew exceeding thresholds.
- Repeated extension requests or off-schedule break-glass usage.
- Direct connections to resources instead of controlled paths.

Metrics should reflect outcomes, such as overdue sessions and revocation latency distributions. "100% of requests have an `end_at` field" does not prove rights expired on time.

## 11. Practical scenario: overnight vendor maintenance

Operations approves request `PAM-REQ-2048` from 22:00 to 00:00. The vendor may diagnose and restart one service; they may not create accounts or change IAM policies.

Timeline:

1. At 21:55, the user tries connecting. The system denies because the window has not started.
2. At 22:05, the user completes authentication and opens a session. Session expiry is 22:50 due to the 45-minute cap.
3. At 22:50, the session hits maximum duration. A new session is created only after re-evaluating remaining valid conditions.
4. At 23:50, the user opens another session. This session's expiry is 00:00, not 00:35.
5. At 23:55, the user submits an extension request until 00:30.
6. By 00:00, no new approval exists. The system blocks continuing actions under the old window and handles sessions, entitlements, and credentials via configured mechanisms.
7. At 00:03, the approver approves a new remaining valid interval. The user connects under the new decision; the expired three minutes do not self-restore under the old entitlement.

If deployment work was handed to an automated system, that job's execution privileges must be governed by a separately approved policy. Do not use background job presence to justify keeping interactive admin sessions open past expiry.

When closing the request, operations reconciles decision logs against gateway and target system results. If membership was removed while an old token still works, revocation has not met design requirements and must be handled as a control defect.

## 12. Testing windows before rollout

Testing must prove both decisions and target-side effect, not merely verify a UI showing "expired".

| Test case | Expected outcome |
|---|---|
| Connect right before `start` | Denied because window has not begun |
| Connect exactly at `start` | Allowed only when all other conditions are valid |
| Connect exactly at `end` | Denied under `[start, end)` convention |
| Open session near `end` | Session expiry does not exceed `end` |
| Continuous active session | Still terminates at absolute limit |
| Keepalive traffic only | Not treated as business activity to evade idle timeout |
| Approval arrives after `end` | Does not activate the old window |
| Extension pending approval | Does not extend current rights |
| Early revocation | Enforcement points reflect revocation within committed bounds |
| Reconnect or resume after `end` | Must re-evaluate and deny old rights |
| Gateway restarts near `end` | Does not reset TTL or restore expired sessions |
| Control plane unavailable | No unauthorized new issuance or extension; old sessions bounded by local mechanisms |
| Revocation task fails | Raises alert, retries, and shows clear incomplete status |
| Using old credential via direct path | Cannot bypass designed controls |
| Overnight shift or display timezone change | Absolute instants and durations stay unchanged |
| Clock skew or jump | Does not create extra rights outside the window |
| Rights removed while old target token held | Verify old token does not keep unauthorized privileges |

For revocation tests, record decision timestamp, effective end timestamp at each layer, and measured error margin. Do not claim instant revocation if the system polls status periodically.

Integration tests should run in authorized environments using test accounts and data, while also testing recovery after session termination operations.

## 13. Common design flaws

**Blocking only new logins:** sessions opened before expiry can keep acting after expiry. Policy is needed for active sessions and target rights.

**Using idle timeout as the sole limit:** users or processes can continuously generate activity. An independent absolute limit is required.

**Granting full TTL on every reconnect:** reconnecting can extend rights indefinitely. Every new session must be capped by the remaining window.

**Assuming SSO logout closes all target sessions:** PAM, OS, and application sessions have distinct lifecycles. Coordination and verification mechanisms are required.

**Allowing automatic extensions when work is unfinished:** turns JIT rights into standing rights. Extensions require authoritative decisions and evidence.

**Equating vault password expiry with invalidation on target:** the two states may differ. Revocation must be executed and verified where credentials are accepted.

**Ignoring background jobs:** the session closed while spawned tasks or created rights remain. Action limits and task execution policies are needed.

**Recording only schedules without measuring outcomes:** schedules are intent; state at enforcement points reflects true effect.

## 14. Comprehension self-check

1. A session opened at 17:55 has a 60-minute max duration, but the window ends at 18:00. What is the latest validity limit of the session?

   The latest limit is 18:00, unless another condition requires ending earlier. Session duration limits never permit exceeding the window.

2. Why is removing an account from a privileged group insufficient to conclude privileges are completely revoked?

   Already-issued tokens or sessions may continue carrying old privileges. Target system mechanisms must be verified and related session/token lifecycles handled.

3. If an extension request is awaiting approval at expiration time, what should the system do?

   Let the old rights expire per policy. Grant or update rights only when a valid new decision and corresponding enforcement mechanism exist.

4. Does closing the PAM connection guarantee a background task on the server stopped?

   No. Tasks can exist independently of the connection; separate execution privilege policies and task management procedures are needed.

5. What evidence shows the window was enforced?

   Denial decisions outside the window, session blocking or termination outcomes, confirmation that entitlements and credentials were revoked, plus enforcement timestamps across relevant layers.

A remote access time window has value when deadlines propagate end-to-end from approval through rights, credentials, and actual sessions. Good design makes time boundaries explicit, revocation mechanisms verifiable, and exceptions accountable.
