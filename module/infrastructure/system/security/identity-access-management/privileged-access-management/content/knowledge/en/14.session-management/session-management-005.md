# Idle timeout in privileged session management

## 1. What is idle timeout?

In Privileged Access Management (PAM), **idle timeout** is the time limit a session is permitted to remain without policy-recognized activity before the system applies a control action.

That action may be locking interaction, requiring re-authentication, disconnecting, or terminating the session within platform-supported scope. The action must be explicitly defined, not merely configured as a number of minutes.

For example, an administrator opens a session via a gateway and steps away. If the session remains active indefinitely, someone accessing the client environment can continue using the granted privileges. Idle timeout helps reduce the exposure window of an unattended session.

However, this mechanism has limitations:

- It does not prove the user left the machine merely due to lack of input.
- It does not stop an actively interacting actor from keeping a session alive.
- It does not automatically revoke other credentials, grants, or access paths.
- It does not guarantee tasks already sent to the target stop running.

The value of idle timeout lies in the activity definition, enforcement point, expiration action, and outcome evidence.

## 2. Distinguishing related time limits

| Limit | Starts or calculated from | Purpose |
|---|---|---|
| Idle timeout | Most recent valid activity | Handles sessions lacking recognized interaction |
| Absolute session lifetime | Start milestone or absolute cutoff | Prevents sessions from extending indefinitely via continuous activity |
| Approval window | Decision allowing work | Bounds when and how long access is approved |
| JIT grant duration | Temporary privilege lifecycle | Bounds assigned privileges |
| Credential or token TTL | Respective authentication mechanism | Bounds credential validity per target capability |
| Network timeout | Connection or network stream state | Detects or handles unresponsive connections |
| Lock-screen timeout | Activity in the user's environment | Locks interface via environment mechanisms |
| Checkout duration | Credential retrieval or usage turn in PAM | Coordinates credential usage rights |

A keepalive can keep a network connection alive without necessarily being user activity. A still-valid token also does not automatically permit reopening a session past its approval window.

Changing a password does not by default terminate already authenticated sessions. Conversely, dropping a session does not make a user forget a password they already know.

When designing PAM, know which limits apply simultaneously and which layer enforces each one.

## 3. One user can have multiple session layers

### 3.1. Common layers

~~~text
PAM UI login session
  → access request and decision
  → gateway session
  → connection to target system
  → login session or processes on target.
~~~

Additionally there may be SSO sessions, cookies, handoff tokens, WebSocket channels, or API connections. Not every layer shares the same lifecycle or the same notion of idle.

### 3.2. Expiration at one layer does not automatically expire another

| Event | What may have occurred | What still needs verification |
|---|---|---|
| PAM UI auto-logs out | Web session can no longer be used as before | Whether already-open gateway sessions are affected |
| Client closes window | Client stopped interacting via that window | Whether gateway and target received termination |
| Gateway closes client channel | One transport path was blocked or dropped | Whether target connection and target session remain |
| Target locks interface | Graphical interaction is locked | Whether session, privileges, and background tasks still exist |
| Handoff token expires | Cannot use that token under old conditions | Whether previously opened session remains active |
| JIT grant removed | Authorization relationship changed | Whether tokens or sessions holding privileges continue |

A "session ended" notification must clearly state the scope actually confirmed by the system.

### 3.3. Defining the unit of application

Idle timeout may apply per session, per channel, or per session group by design.

If a user interacts in session A, sessions B and C should not automatically refresh by default. A continuously polling dashboard page should not keep all privileged sessions alive unless policy permits it.

Timer scope must be clearly defined in policy and evidence.

## 4. Reference architecture and enforcement points

~~~mermaid
flowchart LR
    U["User"] -->|Protocol interaction| C["Client or browser"]
    C --> G["PAM Gateway"]
    P["Session policy and access decision"] --> G
    G -->|Admin channel| T["Target system"]
    G --> S["Session state and deadlines"]
    G -->|Security events| A["Audit and monitoring"]
    S --> E["Expiry orchestrator"]
    E -->|Block, lock, or terminate per policy| G
    E -.->|Action at target if supported| T
    T --> A
~~~

The diagram is a logical model, not a requirement that every block be a separate server.

### 4.1. Client-side timers are not enough

Clients can be closed, disconnected, or fail to run UI code. Users or software can also alter data sent by the client.

An authoritative enforcement point fitting the architecture is needed. Clients can show warnings and assist UX, but should not be the sole decider of whether a session remains permitted.

### 4.2. Gateway must enforce real decisions

Once policy determines a session has expired, the system must handle incoming input, channel continuation, or termination per design.

Do not merely change UI colors while letting interactive channels proceed without restriction.

Slow cleanup tasks can cause termination to finish after the deadline. Distinguish when expiry is decided, when new activity is blocked, and when termination evidence arrives.

### 4.3. Target-native mechanisms are a separate layer

The target system may have its own idle timeout. This is an additional layer, though activity semantics and actions may differ from the gateway.

Do not assume timers share definitions or that a simple minimum value describes full behavior. Inspect what each layer measures and does.

## 5. What counts as recognized activity?

### 5.1. No single definition fits all protocols

A policy may recognize interactive input received by the gateway, an authenticated application action, or another platform-observable event.

Explicitly define:

- Which events count.
- Event source and session binding method.
- When events are accepted.
- Which events are excluded.
- How to handle indeterminate data quality.

### 5.2. Illustrative event table

| Event | Policy consideration |
|---|---|
| Valid interactive session input | May reset timer if policy selects this type |
| Protocol-supported mouse or keyboard activity | Needs clear type and observation point definition |
| Continuous task output | May be system activity; does not prove user presence |
| Transport keepalive | Typically maintains channel; not inherently user interaction |
| Agent heartbeat | Indicates component liveness; does not automatically refresh idle |
| Recording capture or export | Observation activity; not subject input |
| Dashboard polling | Belongs to UI or monitoring service; not inherently target session activity |
| Opening another session | Does not prove the session in question has interaction |
| Screen reading without input | May not be observable via input mechanisms |

This table lists decision points, not defaults of a specific product.

### 5.3. "Valid activity" does not prove human presence

An event can come from client software or automation. The gateway receiving protocol input does not suffice to prove a human is intentionally working.

Idle timeout is not an absolute presence check. Combine it with absolute time limits, privilege reviews, re-authentication, and appropriate monitoring layers.

### 5.4. Events must belong to the right session

Never accept an arbitrary client-asserted `last_active` value as authority to extend a session.

Bind events to session ID, identity, channel, and current state. Input arriving after expiration must not automatically grant reopening if policy requires re-authentication.

## 6. Choosing policy by risk and task

A policy needs more than `idle_duration`:

~~~text
Subject type and role
  → target and environment
  → protocol or access path
  → activity definition
  → idle interval
  → warnings
  → action on expiry
  → resume conditions
  → absolute limits
  → evidence and error handling.
~~~

### 6.1. Different tasks have different characteristics

A production admin session, a read-only diagnostic session, and an automation task do not necessarily need the same policy.

Consider the impact of an abandoned session, effective privileges, safe termination capability, and how the task actually generates interaction.

Do not apply a single number across all infrastructure without understanding semantics and impact.

### 6.2. Time values are design decisions

Examples in this lesson may use a 10-minute idle interval and a one-minute advance warning to illustrate deadline calculation. This is not a universal default recommendation for all organizations.

Real values must fit organizational needs, platform capabilities, and applicable policies.

### 6.3. Idle timeout does not replace least privilege

A short-lived session with full privileges can still cause major impact. Roles and capabilities on the target must match actual need.

JIT limits the duration of privilege grant or access; JEA limits actions. Idle timeout aids session lifecycle management but creates neither of those bounds on its own.

## 7. Calculating deadlines and handling boundaries

### 7.1. Reference timing model

~~~text
idle_deadline = last_accepted_activity + idle_window

effective_deadline = earliest of:
  idle_deadline
  absolute_session_deadline
  approved_access_window_end
  other mandatory design time limits.
~~~

This formula is a logical model when those milestones govern the same session continuation right. Limits in other systems still need corresponding enforcement mechanisms.

### 7.2. Time source and duration measurement

Use an authoritative time source for decisions. Never let clients extend sessions by sending future timestamps.

Within a single process, suitable duration measurement avoids wall-clock adjustment issues. Logs still need correlatable timestamps.

However, local monotonic timestamps cannot simply be copied to another machine after failover. Durable state and recalculation must be designed for distributed environments.

### 7.3. Input near the deadline

Define processing order and boundaries. One model may treat timestamps at or past the deadline as expired.

If an event is received before the deadline and meets policy, the timer can reset. Once expired, late-arriving events do not automatically reopen access.

Avoid race conditions across different components where the same input both extends and terminates a session without consistent rules.

### 7.4. Do not reset absolute limits on every input

Valid input may refresh `idle_deadline`, but should not extend `absolute_session_deadline` or the approval window.

If access authority needs extension, a corresponding mechanism and decision are required. Never use idle timers to circumvent temporary privilege bounds.

## 8. Pre-expiration warnings

### 8.1. Warnings assist users, not replace enforcement

A warning might state:

~~~text
Session will end in approximately one minute without policy-recognized
interaction. To continue, complete the required confirmation
or authentication step.
~~~

Content must accurately reflect real actions. If policy only locks interaction and requires re-authentication, do not claim all target tasks will stop.

If warnings fail to display because the client disconnected, the enforcement point must still enforce the deadline per policy.

### 8.2. Calculating warning times

A model may use:

~~~text
warning_at = effective_deadline - warning_lead_time
~~~

Configuration must be valid for the session type. When multiple limits apply, warnings should reflect whichever limit will actually hit first.

Do not display a client-estimated countdown as if it were the authoritative clock. Final decisions remain with the enforcement point.

### 8.3. A continue button is not an unlimited extension right

Define whether confirmation actions count as activity, require step-up auth, and apply only before or also after the deadline.

A pre-deadline action can refresh idle if policy allows. It never extends the approval window or absolute limit.

Post-expiration requires going through a resume or new-session flow, not simply setting `last_activity` to the current time.

### 8.4. UX must match state

If the system has issued a termination request and awaits target confirmation, a terminating state may be shown within user view permissions.

Do not report fully terminated when only a request was sent. Nor let users keep typing through a seemingly locked UI whose data channel stays open.

## 9. Locking, disconnecting, and terminating differ

| Action | Possible effect | What is not automatically guaranteed |
|---|---|---|
| Lock client UI | Prevents interaction through that UI | Other channels or target session ended |
| Block input at gateway | Stops forwarding interaction along blocked path | Running processes at target stopped |
| Require re-authentication | Re-checks subject conditions | Old privileges or session automatically revoked |
| Disconnect | Closes one or more transport channels | Target login session logged off |
| Terminate target session | Handles specific session via target mechanism | No processes or privileges remain outside that session scope |
| Revoke grant or credential | Changes privilege or auth capability | All sessions holding privileges instantly lose access |

Exact behavior depends on platform and protocol. Runbooks must verify rather than rely on UI button names.

### 9.1. States to separate

A logical model:

~~~text
ACTIVE
  → WARNING
  → EXPIRED_BY_POLICY
  → INTERACTION_BLOCKED
  → TERMINATION_REQUESTED
  → TERMINATED_FOR_CONFIRMED_SCOPE.
~~~

Another branch could be:

~~~text
EXPIRED_BY_POLICY
  → LOCKED_OR_SUSPENDED_FOR_INTERACTION
  → REAUTHENTICATION_REQUIRED
  → resume if permitted, or terminate.
~~~

Labels are illustrative. Not every system has all states or the exact same sequence.

### 9.2. Expired is a decision; terminated is an enforcement outcome

When the deadline arrives, the system may have blocked new input while still closing connections or awaiting target confirmation.

Record decision time and outcomes separately. If a step fails, hold an appropriate pending or unknown state.

Do not use API send time as the definitive timestamp when the target session ceased.

### 9.3. Cleanup may span multiple layers

It may require closing client channels, target channels, related sessions, and handling grants or checkouts per policy.

Idle timeout of one session does not by default rotate all credentials or revoke all account privileges. If required, separate tasks and evidence are needed.

## 10. Reopening or resuming sessions after timeout

### 10.1. Do not let reconnect re-grant privileges automatically

A reconnecting client may present a prior session ID, cookie, or token. Those artifacts do not prove the subject still meets conditions.

Verify session state, deadlines, identity, current privileges, and access conditions. An expired session must never automatically return to `ACTIVE` simply because the network recovered.

### 10.2. Re-authentication and re-authorization

A resume flow may require:

- Identity verification at the required assurance level.
- Checking the user account remains active.
- Checking role, target, and approval decisions.
- Checking absolute deadlines or related grants.
- Checking device or access path conditions if policy requires.
- Logging the resume event and policy version.

Do not infer from successful re-authentication that all prior privileges remain valid.

### 10.3. Resuming the same session vs opening a new one

One platform may support resuming an existing session; another requires a new connection.

Specify what happens to target state, session recordings, credentials, and time limits. Never reset session age to zero if doing so breaches approved absolute limits.

### 10.4. Separate confirmation steps from the target control channel

While locked, actions within the resume flow must not mistakenly forward as commands or input to the target.

Re-enable interaction only after conditions are met. Evidence must show who resumed it, under which policy, and within what bounds.

## 11. Long tasks, continuous output, and users reading screens

### 11.1. No input does not always mean no work

An administrator may wait on a query, tail logs, or read documentation while a session is open. A task may continuously emit output without further input.

If policy is input-based, those situations can still hit the idle deadline. This is expected behavior to anticipate and communicate, not a bug to fix by turning off timeouts automatically.

### 11.2. Output is not by default proof of presence

If every output resets the timer, a background process can keep a session alive for a very long time without supervision.

Policy must select appropriate semantics. Do not switch from input-based to any-traffic solely to avoid one case without assessing impact.

### 11.3. Closing connections does not guarantee stopping tasks

Tasks may continue on the target after the client or gateway disconnects. Behavior depends on execution mechanism and platform.

Distinguish the goal of blocking session usage from canceling a job. If job cancellation is needed, a corresponding mechanism, authority, and evidence are required.

Never report a query, process, or job stopped based solely on a socket-close log.

### 11.4. Designing paths for non-interactive tasks

Long-running automation may fit better as a workload with its own identity, task-scoped permissions, lifecycle, and managed monitoring.

Do not use a continuously open admin session as a covert service identity. Conversely, do not mechanically apply keyboard/mouse rules to every application connection pool.

If an exception exists for a task type, specify clear scope, owner, duration, and termination conditions.

## 12. Multiple gateways, failover, and restarts

### 12.1. Session state needs an authoritative source

When multiple instances can handle a session, define who owns state, who updates `last_activity`, and who holds authority to enforce timeouts.

A timer living only in one instance's memory can be lost when the process stops. Multiple instances may also issue duplicate termination actions without coordination.

Coordination mechanisms must fit the architecture and enforcement scope.

### 12.2. Do not count heartbeats as user activity

Heartbeats may be needed to know a gateway is alive or holds session ownership. They do not prove subject interaction.

If the system continuously updates `last_activity` from heartbeats, idle timeout may never trigger even on abandoned sessions.

Separate component liveness from session activity.

### 12.3. Preserving deadlines across failover

The new gateway must recover or determine timing state via a trusted mechanism. Never start a fresh idle window solely because an instance just picked up the session.

Local monotonic timestamps cannot be copied to another machine and assumed to share meaning. Designs may require durable timestamps, reference state, and rules for skew or downtime.

If evidence is insufficient to continue, apply restricted behavior or require re-verification per policy rather than refreshing the session by default.

### 12.4. Stale timers and new activity

A previously queued timeout task may execute after valid input already refreshed the deadline.

Before terminating, check current state and generation. Never terminate solely from a stale deadline inside a message.

Conversely, an old instance should stop accepting input once its processing lease expires. Coordination bounds must be enforced at relevant points, not merely recorded in metadata.

## 13. Illustrative policy and orchestration pseudocode

The following structures are logical models, not syntax of a specific product.

### 13.1. Policy

~~~yaml
session_timeout_policy:
  policy_id: production-interactive-session
  subject_scope: approved-human-operators
  target_scope: approved-production-targets
  session_scope: individual-gateway-session

  idle:
    window: 10m
    activity_basis: accepted-session-interactive-input
    exclude:
      - transport-keepalive
      - gateway-heartbeat
      - recording-output
      - dashboard-polling

  warning:
    lead_time: 1m
    client_notification: enabled

  limits:
    absolute_lifetime: 30m
    approved_window_must_remain_valid: true

  expiry:
    action_reference: block-input-and-end-defined-session
    record_target_confirmation_separately: true

  resume:
    policy_reference: reauthenticate-and-reauthorize
~~~

The values 10 minutes, one minute, and 30 minutes are illustrative only. Policy fields do not create input-blocking or session-termination capabilities if the platform lacks support.

### 13.2. Handling input

~~~text
on_input_event(session_id, event):
    session, policy = load_current_authoritative_state(session_id)
    now = obtain_time_under_valid_clock_policy()

    if session does not permit interaction:
        return BLOCKED_OR_RESUME_REQUIRED

    if now >= effective_deadline(session, policy):
        mark_expired_and_block_new_interaction(session)
        schedule_defined_expiry_action(session)
        return EXPIRED

    verify_event_subject_channel_and_scope(event, session)
    verify_interaction_is_permitted(event, session)

    if qualifies_as_activity(event, policy):
        update_activity_with_current_generation_check(session, now)

    relay_only_permitted_interaction(event)
~~~

The pseudocode requires sufficient coordination to handle concurrent state. An unconditional read-then-write does not ensure correctness across multiple instances.

### 13.3. Handling deadlines

~~~text
on_timeout_candidate(session_id, observed_generation):
    session, policy = load_current_authoritative_state(session_id)
    now = obtain_time_under_valid_clock_policy()

    if session is already closed:
        return

    if now < effective_deadline(session, policy):
        reschedule_using_current_state()
        return

    atomically_record_expiry_and_enforce_local_interaction_policy()
    execute_supported_expiry_actions_with_tracking_reference()
    record_each_result_and_pending_scope()
~~~

Atomic operations in the state ledger do not make all actions to the target an atomic transaction. Outcomes at the gateway and target still require separate tracking.

## 14. Policy changes and operational error handling

### 14.1. Does a new policy apply to open sessions?

Specify whether sessions use an opening-time policy snapshot or receive updates mid-flight.

If shortening timeouts for open sessions, know how deadlines are recalculated. If lengthening, never automatically exceed approval windows or other privilege limits.

Record policy version, effective timestamp, and impact. Never change config and let instances interpret it differently.

### 14.2. Unobservable activity

Loss of telemetry or input channels neither proves the user is idle nor proves they are active.

Define policy for missing data and bounded continuation. Never blindly set `last_activity` to the current time whenever observation fails.

### 14.3. Target action fails to execute

The gateway may have blocked input while failing to call logoff or close the target session.

Preserve pending handling state, retry with bounds, and escalate per scope. Never mark termination complete merely because the task was queued.

### 14.4. State store or audit failures

Define conditions permitting continued interaction, durable logging, and post-failure task recovery.

Do not let all sessions operate indefinitely just because the state store is unreachable. Behavior must be decided beforehand matching risk level.

Emergency paths, if any, require separate controls and lifecycles—not a global flag disabling idle timeout across all infrastructure.

## 15. Audit and timeout evidence

### 15.1. Events to distinguish

Depending on system capabilities, log:

- Session opened, with subject, target, and policy version.
- Valid activity timestamps or necessary summary info.
- Deadlines and reasons for deadline changes.
- Warnings generated and delivery status per capability.
- Expiration decision.
- Time interaction was blocked.
- Disconnect or termination request.
- Gateway outcome and target confirmation.
- Resume, re-authentication, and authorization decision.
- Errors, unverified parts, and escalations.

Not every input needs copying into timeout logs. Timing evidence can typically use metadata on event type, session, and timestamp.

### 15.2. Illustrative event

~~~json
{
  "event_type": "session_idle_expiry_applied",
  "session_id": "session-081",
  "subject_id": "operator-017",
  "target_id": "production-target-042",
  "policy_version": "session-policy-v7",
  "timeout_reason": "idle",
  "activity_basis": "accepted-session-interactive-input",
  "idle_elapsed_seconds": 600,
  "local_input_state": "blocked",
  "target_termination_state": "pending",
  "action_reference": "termination-081",
  "evidence_reference": "evidence-081"
}
~~~

This is synthetic data. Real records need correlatable timestamps, emitter source, and appropriate scope.

This event proves the system recorded expiry enforcement and blocked input within scope. It does not yet prove `target_termination_state` completed.

### 15.3. Linking with requests, grants, and recordings

A privileged session may relate to approvals, checkouts, credential versions, and recordings.

Retain identifiers to know which sessions timeout affected and which lifecycle objects need follow-up. Do not merge all sessions of the same account into a single session.

Recording continuing to capture output should not refresh idle if policy excludes that activity type. Capture system activity must stay separate from subject activity.

### 15.4. Protecting audit content

Do not log passwords, tokens, or sensitive raw input into timeout events solely to prove activity occurred.

Session logs can also contain account names, targets, or sensitive infrastructure info. Viewing, editing, export, and retention permissions must follow organizational requirements.

History should never be edited to turn a failed termination into a success. Subsequent resolution outcomes must be logged as separate timestamped events.

## 16. End-to-end scenario: production diagnostic session

### 16.1. Scenario policy

An administrator opens a diagnostic session through the gateway. Hypothetical policy:

- Counts activity by valid interactive session input.
- Excludes transport keepalives and target output.
- Idle window is 10 minutes.
- Warning one minute prior.
- Absolute limit is 30 minutes from open.
- On expiry, blocks input and executes termination within supported scope.
- Target confirmation is logged separately.

Milestones are illustrative only, not universal config for every organization.

### 16.2. Timeline

Timestamps in the table share the scenario's timezone.

| Milestone | Event | Deadline and meaning |
|---|---|---|
| 09:00 | Session starts | Initial idle until 09:10; absolute limit 09:30 |
| 09:03 | Valid input accepted | Idle deadline shifts to 09:13 |
| After 09:03 | Channel sends periodic keepalives | Does not reset idle under this policy |
| Through 09:11 | Task continues emitting output | Does not prove subject is interacting |
| 09:12 | Warning before current deadline | User notified if client receives it |
| 09:12:30 | New valid input accepted | Idle deadline shifts to 09:22:30 |
| 09:21:30 | Warning for new deadline | Does not auto-extend session |
| 09:22:30 | No further valid activity | Idle expires and input blocked per policy |
| Afterward | Termination action executed | Gateway and target outcomes logged separately |

If the user keeps interacting continuously afterward, the 09:30 absolute limit must still be enforced. Activity does not extend that milestone.

### 16.3. Input arriving after the deadline

Suppose input arrives at 09:22:31. Under the chosen boundary model, it does not auto-refresh the session.

The user must go through an allowed flow such as re-authentication and re-authorization, or open a new session. The system does not simply set `last_activity=09:22:31` and continue.

### 16.4. State after expiration decision

Suppose the gateway blocks input at the deadline but receives target session termination confirmation a few seconds later.

Reports must keep the two timestamps separate. In the interim, one can say new interaction via the gateway is blocked; one cannot yet say the target session ended without evidence.

If a target task continues persisting, describe it per observability. Do not infer all work stopped merely because the interactive session ended.

### 16.5. User only reading screen

Someone reading output may generate no input for a long stretch. Under this policy, the session can still expire.

Provide warnings and design workflows appropriately. Never add fake-input scripts or count all output as activity just to evade policy.

If real needs demand another path, change the design or use a governed exception, rather than silently disabling limits.

## 17. Idle timeout in incident response

### 17.1. Do not wait for idle when a revocation decision exists

If evidence shows an account or client is compromised, an active attacker can keep sending input and avoid idle timeout.

Revocation in that case requires action per incident decision: blocking new access, blocking or terminating sessions, and handling related credentials and grants per scope.

Do not wait a full idle window before acting on a session identified for revocation.

### 17.2. Timeout is a signal, not proof of compromise

Many expiring sessions may reflect reading output, UX friction, or how policy recognizes activity.

Inspect context before interpreting. Never label every timeout suspicious or every non-timing-out session safe.

### 17.3. Checking remaining privileges

After session termination, there may still be:

- Exported credentials.
- Standing grants or roles.
- Other valid tokens.
- Out-of-gateway sessions.
- Persistent tasks or changes on the target.

Idle timeout handles only its designed scope. Other layers need separate procedures and evidence when broader revocation is the goal.

### 17.4. Preserving evidence during intervention

Know which actor requested termination, what the system blocked, the target outcome, and unverified portions.

Never delete session records to make a session vanish from dashboards. Doing so can destroy investigative capability while sessions or tasks remain live.

## 18. Scenarios requiring verification

| Scenario | Outcome to observe |
|---|---|
| No valid activity | Session hits deadline and acts per policy |
| Keepalive only | Does not reset timer if policy excludes it |
| Continuous output | Behavior matches chosen activity definition |
| Dashboard polling | Does not accidentally refresh target sessions |
| Input before deadline | Refreshes idle per policy, preserves absolute limit |
| Input at or after expiry boundary | Does not auto-restore session violating rules |
| Stale timer runs after new activity | Reloads state; does not falsely terminate on old deadline |
| Warning fails to reach client | Deadline enforcement still follows design |
| One person with multiple sessions | Activity does not mistakenly keep other sessions alive |
| Client disconnects and reconnects | Does not reset deadlines or skip privilege checks |
| Account loses rights before resume | Does not continue via cookies or re-auth alone |
| Gateway failover or restart | Preserves timing semantics and state |
| Untrusted clock or telemetry | Follows missing-data policy; does not auto-refresh |
| Target action fails | Retains pending, bounded retries, and evidence |
| Long task still runs post-disconnect | Reports accurate scope; does not claim job canceled |
| Policy changes while session open | Behavior follows agreed rules with history |

### 18.1. Observe at the right layer

Verify UI, gateway, and enforcement points within scope. An accurate screen countdown does not prove the backend blocks input on time.

An API acknowledging a logoff request also does not guarantee the session ended. Understand response semantics.

### 18.2. Verify without unplanned impact

Select representative environments, accounts, and tasks. No need to run a critical production job and abruptly kill the session just to prove timeout.

The goal is verifying actual mechanisms, limits, and recovery within authorized scope.

### 18.3. Keep untested areas clear

If failover has not been rehearsed or target-side confirmation is unsupported for a target type, report that limitation along with owner and remediation plan.

Never roll `NOT_TESTED` or `UNKNOWN` into `PASS` in summary reports.

## 19. Metrics and long-term policy management

### 19.1. Meaningful metrics

Track:

- Sessions with explicit timeout policies by type and environment.
- Sessions expiring due to idle, absolute limits, or other reasons.
- Latency from deadline to input block.
- Latency from termination decision to confirmation at each layer.
- Termination actions still pending or unknown.
- Resumes denied due to expired rights or windows.
- Cases where failover lost or altered deadlines.
- Exceptions and exception lifetimes.
- Divergence between activity definitions and observed behavior.

Do not use high numbers of closed sessions as the sole target. An unnecessarily disruptive policy does not by itself prove better control.

### 19.2. Denominator and scope

Adoption rates within managed sessions do not prove all admin paths pass through controls.

Know which APIs, consoles, accounts, or direct paths remain outside the gateway. That scope needs appropriate measures and accountability.

### 19.3. Protecting policy modification permissions

Someone changing the idle window, activity types, or expiry actions can extend privileged access usability.

Control and log history for such changes as privilege-impacting changes. In particular, switching to counting every heartbeat as activity can defeat timeout without setting duration to infinity.

### 19.4. Review when systems change

Changing clients, protocols, gateways, or HA mechanisms can alter input and timing semantics.

Re-verify related assumptions. An old verification suite does not prove a new deployment behaves identically.

## 20. Common mistakes and applied exercise

### 20.1. Common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Browser-only timer | Backend can keep accepting interaction | Enforce at authoritative point |
| All traffic counts as activity | Keepalives or output keep session forever | Define activity per objective |
| Dashboard interaction refreshes all sessions | Abandoned sessions stay alive | Bind strictly to session scope |
| Resetting idle on reconnect | Clients can extend sessions by reconnecting | Restore deadlines and re-evaluate conditions |
| No absolute limit | Continuous input sustains sessions very long | Manage both absolute time and authority |
| Warning treated as enforcement | Session unblocked when UI fails | Separate warnings from backend actions |
| Closing socket treated as target logoff | Sessions or tasks may remain | Verify at relevant layers |
| Stale timer kills newly active session | Untimely disruption | Check current state and generation |
| HA heartbeat updates `last_activity` | Idle never triggers | Separate liveness and activity |
| Failover grants fresh window | Exceeds defined time limits | Design durable state and timing |
| Resume needing only old token | Continues invalid privileges | Authenticate and authorize under current conditions |
| Logging raw keystrokes in timeout logs | Sensitive data exposure | Log necessary metadata |
| Disabling timeout due to long tasks | Creates standing exceptions | Design task paths and bounded exceptions |
| Reporting terminated on request send | Overstates evidence | Separate decision, request, and confirmation |
| Waiting for idle on revoked session | Subject can keep interacting | Execute revocation per incident decision |

### 20.2. Exercise

A PAM system configures idle timeout on the web UI. Dashboard polling at short intervals updates `last_activity` for all of the user's sessions. A CLI session continuously outputs logs. When the browser closes, the gateway only drops the client channel and reports session terminated. After failover, the new gateway starts the timer from scratch.

Analyze:

1. Which session layers are being conflated?
2. Should UI polling and output refresh the timer given the goal of handling abandoned sessions?
3. Is reporting session terminated sufficient evidence?
4. Why can failover extend access?
5. How should activity and deadlines be bound?
6. Which scenarios need verification before acceptance?

Analysis guidance:

- Web, gateway, connection, and target sessions have separate lifecycles.
- Policy must define valid events; UI polling and output do not prove user presence.
- Dropping one channel does not prove target logoff or task stoppage.
- Restarting timers can grant extra time outside policy.
- Require session-scoped activity, authoritative time sources, absolute limits, and state preserved across failover.
- Must verify no activity, keepalives, output, boundary input, resume, multiple sessions, termination failures, and failover.

## 21. Key points to grasp

Idle timeout is a session lifecycle control based on defined activity types. It is effective only with an enforcement point, trusted deadlines, and clear actions.

Activity, keepalive, liveness, and output are distinct concepts. Policy expiry, input blocking, disconnection, and target session termination are also distinct outcomes.

When evaluating a design, follow the session from open through activity, warnings, deadlines, resume, or termination. Each step requires corresponding scope, accountability, and evidence; never extrapolate from one layer to the entire system.
