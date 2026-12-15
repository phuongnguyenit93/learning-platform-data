# Session reconnect in PAM

Session reconnect is re-establishing interactive capability after a connection path of an access session is interrupted. In Privileged Access Management (PAM), reconnect must preserve the exact identity, privilege scope, time limits, and evidence chain of the session while accounting for actual state on the target system.

Losing connectivity does not mean the target session ended. Conversely, reopening the PAM UI does not prove the prior shell, graphical session, or application connection still exists. Therefore, reconnect is a new access decision within the context of an existing session, not merely an automatic transport retry.

This lesson focuses on administrative sessions through a gateway or broker. Exact behavior depends on protocol, OS, application, and PAM product capabilities; there is no single universal resume mechanism for all session types.

## 1. Objectives and terminology

After this lesson, learners can:

- Distinguish transport reconnect, target session reattach, and opening a new session.
- Identify which state persists when client, gateway, or target loses connectivity.
- Design identity, privilege, and time-limit checks prior to allowing reconnection.
- Prevent session hijacking, mis-attaching sessions, and creating multiple controllers outside policy.
- Maintain metadata, recordings, and audit trails across multiple connections.
- Handle in-flight operations without automatically replaying tasks that may already have executed.

| Term | Meaning in this lesson |
| --- | --- |
| PAM logical session | Access management unit bound to human or workload, target, policy, and time scope |
| Connection | A client–gateway or gateway–target channel per architecture |
| Target session | Shell, graphical session, application session, or equivalent object on the target |
| Reconnect | Re-establishing one or more channels after interruption |
| Reattach or resume | Attaching back to an existing session state when supported by mechanisms |
| New session | Creating new access state; may require a new decision, credential, or approval |
| Grace period | Window during which reconnect is considered per policy, not an arbitrary extension right |

## 2. Identifying which layer disconnected

```mermaid
flowchart LR
    CLIENT[Administrator client] --> FRONT[PAM portal or gateway]
    FRONT --> TARGET[Target system]
    POLICY[Identity and policy] -. access decision .-> FRONT
    VAULT[Vault or authorization service] -. credential or grant .-> FRONT
    FRONT --> AUDIT[Audit and recordings]
    TARGET -. target state when available .-> AUDIT
```

In this reference diagram, at least three scenarios must be distinguished:

| Interruption point | What may still persist | What must not be assumed |
| --- | --- | --- |
| Client to gateway | Gateway may still hold channel to target | Current user remains authorized to reattach or output is still fully captured |
| Gateway to target | Session or processes on target may remain or have ended | New connection will resume the exact old shell or state |
| Complete gateway failure | Target may hold an unobserved session | Another gateway inherently has enough state to take over |
| Control or observation channel lost only | Data channel may still remain active | Missing heartbeat means no privileged operations remain |

Tracking state per layer avoids slapping one `disconnected` label onto all components. When the target is no longer observable, an appropriate state may be unknown rather than ended.

## 3. Reconnect means different things by protocol

### 3.1. Terminal and SSH

A new SSH connection does not universally restore a lost shell across all deployments. If only the client–gateway leg dropped while the gateway kept the target connection, a product may allow the client to reattach to that channel.

If the gateway–target channel dropped, opening a new SSH connection is normally a fresh connection setup. Resuming previous work depends on mechanisms deployed at the gateway or target, such as a workspace supporting state reattachment.

Do not assume all processes exit when SSH drops. Some jobs may continue depending on how they were launched and target config. Check state rather than reopening and automatically re-running the last command.

If a session-persistence mechanism runs on the target, it also falls under privilege management and audit scope. Never let it become a path to continue exercising privileges past PAM time limits simply because a new channel reconnected.

### 3.2. Remote graphical sessions

Some graphical environments distinguish disconnect from logoff. Target sessions can retain applications and data while no client is connected.

Reconnect must identify the exact target session, authorized controller, and time limits. Logging in with the same shared account does not prove a session belongs to the current requester.

If a connector or target cannot safely distinguish multiple people's sessions under a shared account, adjust the identity model, concurrency limits, or deny reattach in that scenario. Never arbitrarily attach the user to the "most recent session".

### 3.3. Databases and applications

A new connection may not carry over prior transactions, session variables, locks, or application state. Behavior on disconnection must be defined per target system.

If the client loses response after a write request, it is uncertain whether the request did not execute. Automatic retries can cause duplicate effects. PAM reconnect does not replace application idempotency or business reconciliation.

### 3.4. Consoles and web sessions

Cookies, tokens, and provider authentication states have independent lifecycles. Restoring a proxy channel does not necessarily restore or extend an application session.

Never put cookies or resume tokens into public metadata for reconnect convenience. They can act as bearer credentials enabling session hijacking if exposed.

## 4. What must a reconnect policy bind?

| Attribute | Question requiring an answer |
| --- | --- |
| Subject | Who may reconnect: initiator, approved handover actor, or which workload? |
| Logical session | Which session is resuming and what is its relationship to prior connections? |
| Target | Do target, environment, and bound target session match? |
| Effective identity | Does the target account or role still fit permitted scope? |
| Approval and policy | Is reconnect within approved scope and current policy? |
| Time | Still within grace period, absolute limit, and grant expiry? |
| Authentication assurance | Is re-auth or step-up required due to age or risk? |
| Count and concurrency | Are reconnect attempts or simultaneous controllers bounded? |
| Evidence | Can the gateway sustain committed audits and recording? |
| Target state | Is the session known alive, ended, or unknown? |

Approval for a session includes reconnect only if policy defines it. Never use reconnect to open unlimited fresh target sessions under a single-use approval.

If the actual operation spawns a new session or expands privileges out of scope, evaluate it through the corresponding new-session flow. A UI "reconnect" button does not dictate the action's nature at the target.

## 5. Checking identity and privileges at reconnect time

### 5.1. Authenticate the current caller

Authenticate the human or workload sending the request. A session ID, link, or knowing the target name is insufficient to continue a privileged session.

Bind the caller to permitted session participants, tenant, and environment. If takeover or assistance occurs, it must be an authorized role and action with separate auditing.

Define when re-authentication is required. For example, policy may demand step-up auth after long interruptions, device posture changes, or risk signals. Never assume a still-valid PAM portal cookie suffices for every reconnect.

### 5.2. Evaluate current privilege state

Check that the user account remains active, approval has not been revoked under applicable rules, the grant remains valid, and the target is not isolated. Policy at session open is not a license to ignore new restrictions.

If effective roles at the target changed mid-session, know whether reconnect reattaches to that privilege state. Do not merely check the initial account while ignoring a target session holding elevated privileges.

When target state cannot be observed well enough to guarantee mandatory obligations, apply restricted mode or reconciliation per design. Never treat missing state as valid.

### 5.3. Check right before actual attachment

Changes can occur between policy evaluation and when the gateway attaches to the session. Flows must narrow that gap and check critical constraints at enforcement points.

If approval is revoked or termination is requested while reconnect is pending, never let a stale authentication result revive the session. Coordinate connection state and generation appropriately.

## 6. Resume tokens and control rights

### 6.1. Distinguish identifiers from capabilities

`session_id` is a reference identifier when defined as such by design. Resume tokens or artifacts used to attach to a session can carry access authority and must be protected like credentials.

When using reconnect tokens, design properties such as:

- Bound to session, authorized subject or recipient, tenant, and appropriate gateway or service.
- Short-lived per purpose and never exceeding applicable access bounds.
- Capable of checking usage status or revocation per system requirements.
- Transmitted over protected channels; never in URLs, logs, traces, or uncontrolled notifications.
- Rules for replay, replacement, and suspected compromise handling.

A valid signature alone does not prove a token has not been reused or the session unrevoked. Verification must fit the system's trust model and state.

### 6.2. Single controller or multiple?

If only one controller is allowed, control takeover must be coordinated atomically or by an equivalent mechanism. Two tabs reconnecting simultaneously must not produce two unexpected controllers.

If co-control is permitted, it must be an explicit mode with appropriate identities, roles, and evidence. View-only participants should not be able to send input just by attaching to the same session.

When rotating tokens or transferring control, account for old clients still running. Never rely on closing a new window to ensure an old client lost access.

## 7. Time limits must not extend due to reconnect

### 7.1. Timeout types

| Limit | Meaning |
| --- | --- |
| Absolute access limit | Permitted end timestamp per policy or approval |
| Grant or credential lifetime | Actual validity of privileges or auth material |
| Idle timeout | Inactivity limit per chosen definition |
| Disconnected timeout | Duration a disconnected state may persist before action |
| Reconnect grace period | Window during which reconnect is considered after interruption |

Timers should not arbitrarily reset to the full initial duration. In particular, reconnect never refreshes approval or grant absolute limits.

Idle requires a definition: no user input, no protocol activity, or another signal. Keepalives do not necessarily prove a user is working.

### 7.2. Time limit example

A session has access until 02:30 UTC, a target grant until 02:25, and a 5-minute reconnect grace period. If disconnected at 02:10, reconnect consideration should not pass 02:15 under this grace period, and post-reconnect access must still end per applicable limits.

If disconnected at 02:24, an extra 5 minutes of activity cannot be granted despite the grant expiring at 02:25. Apply remaining limits and target mechanisms, or deny if policy cannot be met.

Numbers above illustrate constraint binding, not defaults for every environment. Also define exact time boundaries and behavior near limits.

For static passwords, an `access_until` metadata field does not invalidate the password on its own. Secure reconnect must tie into session controls, target privileges, and actual credential lifecycles.

## 8. Reference reconnect flow

```mermaid
flowchart TD
    ACTIVE[Observed active session] --> LOST[Channel interruption detected]
    LOST --> OBSERVE[Determine known and unknown states]
    OBSERVE --> REQUEST[Reconnect request]
    REQUEST --> AUTH[Authenticate caller and evaluate current rights]
    AUTH -->|Conditions unmet| DENY[Block reconnect and handle lingering state]
    AUTH -->|Eligible| RESERVE[Reserve attach or control right]
    RESERVE --> CLASSIFY[Determine reattach vs new session]
    CLASSIFY -->|Reattach supported| ATTACH[Attach exact session and connection generation]
    CLASSIFY -->|New session needed| NEW[Evaluate via new-session authorization flow]
    ATTACH --> VERIFY[Verify outcome and continue capture]
    VERIFY --> ACTIVE
    ATTACH -->|Outcome unknown| RECON[Reconcile before retrying]
```

This is a logical flow. Blocking reconnect does not mean the target session terminated; cleaning up remaining privileges, sessions, or tasks is a separate tracked step.

The pseudocode below illustrates constraints, not a product API:

```text
caller = authenticate_current_caller(request)
session = load_bound_session(request.session_id)
verify_caller_can_resume(caller, session)
decision = evaluate_current_reconnect_policy(caller, session, context)
deny_unless_permitted(decision)
verify_remaining_time_and_target_binding(session)
attempt = reserve_reconnect_attempt(session, caller, request.idempotency_key)
mode = classify_supported_resume_mode(session, observed_target_state)
if mode_requires_new_session(mode):
    continue_via_new_session_authorization(attempt)
else:
    verify_attempt_is_current(attempt)
    attach_to_bound_session_once(attempt)
record_observed_outcome_without_secret(attempt)
```

Checks must hold at the backend and enforcement points. Disabling a UI reconnect button is insufficient against concurrent requests or parameter tampering.

## 9. Concurrency, retries, and uncertain outcomes

### 9.1. Two clients reconnecting together

Bind each attempt to session, caller, target, mode, and connection generation. Use coordination so only authorized parties hold control.

Idempotency keys help detect resends of the same operation. They must be scoped; reusing a key across different sessions, subjects, or targets must be rejected or flagged as conflict.

Never treat a client-chosen key as proof of authorization to retrieve an old operation's result. Authentication and permission checks remain required.

### 9.2. Stale callbacks or heartbeats

An old attempt may respond after the user already reconnected via a newer attempt or the session terminated. Accepting only the latest-arriving message can overwrite current state with stale data.

Retain attempt IDs, connection IDs, per-source sequence numbers, or appropriate generations. Allow only valid attempts to update control rights and current state.

This is not a reason to discard old evidence. Late events retain historical value, yet must never reopen a terminated session.

### 9.3. Timeout after attaching

The gateway may have attached to the target session while the client missed confirmation. Blind retries can open extra channels, extra sessions, or extra controllers.

Hold a `reattach_uncertain` or equivalent state and reconcile before initiating a new action. If a single-use token was consumed, never treat it as unused merely because the response failed.

Replacement artifacts may be issued after verifying current state and rights if design permits. Never automatically refund usage counts or restore old tokens.

### 9.4. Retry limits

Set caps on attempts, backoff, and total duration. Stop upon expired rights, expired grace periods, revocation, target mismatch, or account-lockout risk.

Distinguish network errors from auth errors, missing permissions, and non-existent session states. Do not keep hammering old credentials just because the first attempt failed to reconnect.

## 10. Gateway failure and takeover capability

### 10.1. Do not equate HA with session resume

A gateway cluster can keep accepting new connections when a node fails without inherently taking over existing channels. Protocol state, memory, ephemeral credentials, or channel-protection material might not be shared in a resumable way.

Specify clearly what the product supports: client reconnecting to the same gateway, re-establishing target connections, attaching to preserved target sessions, or only opening new sessions.

Never advertise gateway switching as seamless session continuation if shells or app states actually reset. Metadata and operator notices must reflect true behavior.

### 10.2. Preventing dual-gateway control

If an old gateway is not confirmed stopped, a new gateway should not seize the same session without proper coordination. Consider old channels, control rights, and ability to keep sending input to the target.

Control-plane locks or leases only provide full protection if execution paths prevent stale tasks from continuing out of authority. Where unguaranteeable, restrict operations, close old paths via supported mechanisms, or escalate to human-handled recovery.

### 10.3. When target session persistence is unknown

Reconcile using an authoritative source: gateway, agent, or target API if available. Use target session references and identity bindings rather than arbitrarily picking any session with the same username.

If unable to verify safely, do not silently create a new session while calling it resuming the old one. Block reattach and evaluate a separate new session while tracking the unknown old session.

## 11. Never automatically replay in-flight operations

Dropping connectivity after sending a command does not reveal whether it was received, is running, completed, or never reached the target. Reconnect does not resolve that uncertainty by resending all input.

For example, an administrator sends a configuration change and loses response. Automatic resending can duplicate impact or overwrite newer state. Inspect application or target results first.

Practical rules include:

- Never auto-resend commands, clipboard actions, or business requests simply because the UI reconnected.
- If the protocol layer supports data-stream resume, use its native mechanism; never infer replaying entire commands is safe.
- Mark operation state unknown and guide operators toward appropriate reconciliation methods.
- Separate restoring output display from re-executing input.
- For non-interactive tasks, rely on job tracking or application idempotency where available rather than terminal lifecycles.

Buffered output can also hold sensitive data. Serve it only to currently authorized subjects; never treat buffers as public data just because they appeared earlier in the session.

## 12. Audit, metadata, and recording continuity

### 12.1. One logical session, multiple connections

Keep the session ID stable when policy defines it as the same session; generate connection IDs and reconnect attempt IDs for each attempt. If it is actually a new session, assign a new identifier and link back to the prior session where needed.

Useful events include:

| Illustrative event | Info to retain |
| --- | --- |
| `connection.lost` | Interrupted layer, observation source, timestamp, and unknown states |
| `reconnect.requested` | Caller, session, device or source if applicable, attempt |
| `reconnect.authorized` or `reconnect.denied` | Decision reference, policy, reason, remaining limits |
| `reconnect.reserved` | Subject or gateway holding attach rights, generation if used |
| `session.reattached` | New connection, target session reference, and observed outcome |
| `reconnect.uncertain` | Failure point, unknowns, remediation owner |
| `controller.changed` | Prior person/client, new party, reason, and control rights |
| `session.terminated` | Termination outcome at respective layer, not merely sent command |

Never log resume tokens, cookies, passwords, private keys, or credential-bearing responses into audits. Use necessary references and authorize metadata too.

### 12.2. Evidence gaps

If the client disconnects while the gateway continues capturing from the target, recording may stay continuous. If the gateway loses capture ability, gaps can arise. Explicitly document observed sources and intervals.

Link recording segments via manifests or equivalents. Preserve ordering, timestamps, sources, and completeness status per system capabilities.

Never stitch segments into a seemingly seamless video hiding unrecorded intervals. If only an estimated gap interval is known, record uncertainty rather than fabricating exact timestamps.

Verify recording both before and after reconnect. A "recording enabled" label does not prove new segments uploaded or received full protection.

### 12.3. Duration and reporting

Logical session span, total active channel time, and disconnected intervals are distinct quantities. Define them clearly before reporting or using in policy.

Never subtract all disconnected intervals from absolute limits just to guarantee users a fixed amount of active time. If policy grants a separate active-time budget, it must still stay within overall approved limits.

## 13. Illustrative reconnect policy

The configuration below expresses intent, not a product schema:

```yaml
reconnect_policy:
  policy_id: privileged-maintenance-reconnect
  scope_ref: approved-production-session-group
  identity:
    require_current_caller_authentication: true
    allowed_participant_profile_ref: original-controller-and-approved-handover
    assurance_profile_ref: privileged-session-reauthentication
  binding:
    require_same_target_scope: true
    target_session_verification_ref: supported-target-session-check
    controller_mode: single-controller
  time:
    grace_profile_ref: approved-disconnection-grace
    preserve_absolute_access_deadline: true
    honor_target_grant_deadline: true
  execution:
    retry_profile_ref: bounded-reconnect-attempts
    uncertain_outcome_action: reconcile_before_new_attach
    unsupported_resume_action: evaluate_new_session_separately
  evidence:
    recording_profile_ref: privileged-session-continuity
    require_gap_visibility: true
```

Each reference must map to real behavior: auth level, limits, retry counts, target verification method, and evidence criteria. Config flags do not prove backend enforcement.

If a condition cannot be met for a protocol or target in use, adjust the flow and acceptance criteria. Never label an unsupported behavior as safe.

## 14. Scenario: engineer loses network during Orders maintenance

An operates via gateway on a production server. The logical session is permitted until 02:30 UTC, target grant until 02:25, and illustrative policy considers reconnect for 5 minutes after drop.

### Step 1: Detecting interruption

At 02:10, the client loses network. The gateway still observes the target channel active and keeps capturing per config. Metadata logs client disconnected, not target session ended.

A maintenance command just sent has an outcome unknown to the user. The reconnect flow does not auto-queue that command for resending.

### Step 2: Authentication and binding

At 02:12, An sends a reconnect. PAM authenticates the current caller and checks policy, approval, grant, and target. A request from someone else knowing the session ID is denied.

The gateway cross-checks the exact target session and control rights. Two tabs from An sending concurrent requests are coordinated into one attach or return existing state per design.

### Step 3: Reattaching to the right state

The new channel attaches to the existing session supported by the product. The new connection ID links to the old session ID, buffered output is served per current rights, and recording segments retain linkage.

An verifies the maintenance command status via an appropriate source before deciding next steps. Never infer that losing screen visibility meant the command did not run.

### Step 4: Applying remaining limits

Reconnecting at 02:12 does not grant a full fresh duration. The grant still expires at 02:25 without a valid new decision and matching mechanism.

If An requests again after rights expire or the session terminated, PAM refuses to resurrect the session. Continuing work must go through an appropriate new access flow.

### Variant: gateway failed

If the old gateway is down and the architecture cannot transfer state, the new gateway does not falsely claim it resumed the same shell. The system reconciles the old session and evaluates opening a separate new session if needed.

Cases where the target retains an insufficiently controlled privileged session must continue being tracked. A new client connecting successfully does not resolve that leftover state.

## 15. Acceptance testing matrix

Execute tests in approved environments and scopes; never disrupt production connectivity merely to test a feature label.

| Case | Pass condition |
| --- | --- |
| Client channel drops while target stays active | Layers separated, rights rechecked, right session reattached when supported |
| Target channel lost | Old state not assumed continuing; selects right resume or new-session flow |
| Another person uses session ID | Denied despite knowing identifier |
| Reconnect artifact replayed | Usage, expiry, and caller bindings enforced |
| Two clients attach concurrently | No dual controllers violating policy |
| Approval or grant revoked while pending | Stale decision cannot reopen access illicitly |
| Reconnect near cutoff | Never exceeds absolute or actual grant deadline |
| Gateway switches nodes | Behavior matches product capability without losing control of old gateway |
| Confirmation lost after attach | Reconciles before new attach; never auto-resets usage counts |
| Stale callbacks or heartbeats arrive late | Never overwrites new state or resurrects terminated sessions |
| Pre-drop command outcome unknown | Does not auto-replay business operations |
| Recording has gaps | Displays and preserves evidence of missing parts |
| Target uses shared account | Never mis-attaches another's session from username alone |
| Logs, traces, and exports | Expose no resume tokens, cookies, or credentials |

Useful metrics include reconnect success rate by protocol, outage duration, denial counts by reason, unknown target sessions post-gateway failure, control conflict events, and unaddressed recording gaps.

A high reconnect rate is not the sole goal. A system that properly rejects expired requests outperforms one that reconnects everything by bypassing controls.

## 16. Design exercise

Design reconnect for a terminal session and a graphical session:

1. Diagram client, gateway, and target layers; identify which state persists when each channel drops.
2. Define when to preserve `session_id`, when to generate a new `connection_id`, and when to open a new logical session.
3. List checks for caller, target, effective identity, approval, and current privileges.
4. Compute reconnect limits when grace period, session limit, and grant limit differ.
5. Describe anti-replay for tokens and coordinating two clients reconnecting together.
6. Handle timeout post-attach and old gateways not confirmed stopped from sending input.
7. Design evidence for recording gaps and unknown-outcome commands.
8. Write termination criteria when safe resume is impossible yet the target may still hold a privileged session.

The design passes when reconnect restores only permitted interactive capability, preserves all limits, and never hides unknown states. In PAM, continuing a session must always accompany continuing control of identity, privileges, and evidence.
