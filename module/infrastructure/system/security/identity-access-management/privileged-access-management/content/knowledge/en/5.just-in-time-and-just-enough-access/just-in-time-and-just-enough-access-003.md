# TTL of Privileged Access

## 1. What question does TTL answer in PAM?

In Privileged Access Management (PAM), TTL (*time to live*) is the validity duration of an access grant object or access credential. When saying "administrative access has a 20-minute TTL", one must clearly define which object expires, when counting begins, and which component enforces expiration.

TTL helps turn standing administrative privileges into access that exists only for an intentional interval. However, a number on an access request portal does not guarantee the target system actually stops permitting actions when time runs out.

Three questions must be answered together:

1. **Who can do what on where?** Identify the human or workload, permitted actions, and resources.
2. **Permitted from when until when?** Define start milestone, hard deadline, and early termination conditions.
3. **What mechanism prevents continued access?** Identify where permissions are checked and how credentials, sessions, and derived privileges are handled.

In the JIT and JEA chapter, TTL is the time dimension of **JIT — Just-in-Time**, while **JEA — Just-Enough Access** restricts the set of operations and resources. All-powerful privileges for 5 minutes can still cause major damage; very narrow privileges with no expiration still create lingering access. PAM design needs both dimensions.

This lesson applies to human administrative accounts, service accounts, and sensitive infrastructure access. Duration values in examples are hypothetical for design purposes, not mandatory standard timeouts for every organization.

## 2. Do not collapse all deadlines into one TTL

A JIT request typically creates multiple objects with different lifecycles:

| Object or deadline | Meaning | What must not be implicitly assumed |
|---|---|---|
| Approval wait time | Duration a request remains under review | Being approved means access has become effective |
| Activation deadline | Deadline for the requester to begin using the approval | While unactivated, the approval can be held indefinitely |
| Grant TTL | Duration a JIT access grant remains valid | Every token and connection ends automatically with the grant |
| Credential or token TTL | Time an authentication or authorization credential remains accepted by its mechanism | An expired token immediately stops all already-launched work |
| Absolute session limit | Hard deadline for a session to continue | Continuously active users get their session extended |
| Idle timeout | Duration of inactivity before closing a session | Active sessions are still bounded by the same mechanism |
| Vault password checkout duration | Duration checked out or usable per vault policy | A password copied externally loses validity when checkout ends |
| Evidence retention period | Duration for retaining logs, approvals, session recordings | When access expires, evidence must be deleted |

The **grant TTL** is the focus of this lesson. Other TTLs must be coordinated so grant expiration has practical effect.

For example: Lan is granted database admin access from 09:00 to 09:20. A credential issued at 09:15 with its own 30-minute lifetime will create an unintended access window if the database still accepts it after 09:20 and no other inspection layer exists. If an already-authenticated connection continues running queries after 09:20, deleting the grant on the PAM portal is not enough to prove access stopped.

For static passwords, checkout expiration only ends the lease according to the vault system. To invalidate an extracted copy, the credential must be changed at the authentication target or another verified access-blocking mechanism must exist. Password revocation can affect applications sharing the account, so dependency management must be built into the design.

## 3. Define start milestones and deadlines precisely

### 3.1. Two common start models

**Starts at approval or grant:** if approved at 09:00 with a 20-minute TTL, access expires at 09:20 even if the user does not log in until 09:12. This model is simple, but can waste most of the useful time when provisioning or login is slow.

**Starts at activation:** approval allows activation before a certain time; TTL starts upon successful activation. This model requires an activation deadline so an old approval does not become administrative access usable at will days later.

Example:

- Request approved at 09:00.
- Must activate before 09:10; at exactly 09:10 it is already considered past activation deadline.
- User activates successfully at 09:07.
- Permitted TTL is 20 minutes; the change window ends at 09:25.
- Grant expires at 09:25, because the change window caps the 09:27 deadline calculated from activation.

Define explicitly which event counts as "successful activation". If the target system only becomes ready a few minutes after provisioning, do not automatically add the delay onto the approved deadline. A failed grant can be ended and a new grant created if policy permits, but with clear decisions and audit trails.

### 3.2. Use absolute expiration timestamps

A simple model:

```text
allowed_duration = min(requested_duration, policy_max_duration)

expires_at = min(
    activated_at + allowed_duration,
    approved_window_end,
    parent_grant_expires_at
)

valid(now) = status == ACTIVE
             and activated_at <= now
             and now < expires_at
             and no_revocation
             and required_context_is_still_valid
```

`approved_window_end` and `parent_grant_expires_at` participate only if present. If `expires_at <= activated_at`, activation must be denied. At exactly `expires_at`, access is already expired; do not add an implicit grace period.

`expires_at` should be an absolute timestamp exchanged in a format with an explicit timezone, such as `2026-11-26T02:25:00Z`. The UI can display local time alongside the timezone. In the formula, current time must come from an authoritative component, not a browser's clock or timer as the decision source.

Distinguish "can be activated until 09:10" from "all access must cease before 09:10". The first caps the start time; the second caps the end time. Field names and UI labels must accurately convey this meaning.

## 4. Choose TTL by work and risk

A reasonable TTL suffices for a defined task while limiting the window for credential abuse or forgotten privileges. There is no single optimal number for all PAM access.

Factors to consider:

- **Privilege level:** viewing service status differs from changing authentication configuration, creating admin accounts, or reading secrets.
- **Resource sensitivity:** test environments, production systems, and systems storing sensitive data carry different consequences.
- **Actual operation duration:** measure task execution time, including verification and approved recovery steps.
- **Session control level:** access via a blocking proxy differs from downloaded credentials used directly.
- **Access context:** device posture, authentication freshness, change schedule, and anomaly signals can affect the decision.
- **Revocation capability:** systems lacking instant session termination or token invalidation require grant patterns suited to those limits.
- **Subject type:** human administrators operating manually differ from workloads needing automatically issued short-lived credentials.

A hypothetical table for a practice exercise:

| Task | Least privilege | Illustrative TTL | Early termination condition |
|---|---|---|---|
| View logs to investigate an error | Read logs of one service | 15 minutes | Diagnosis complete or access context no longer valid |
| Restart a service | Run allowed command on target host | 10 minutes | Service verified stable |
| Configuration change per ticket | Edit approved config group | 30 minutes | Ticket canceled or out-of-scope behavior detected |
| Workload executing a deploy step | Deploy permission for one component | 5 minutes for the step credential | Deploy step canceled or failed |

These numbers must be tuned using operational data. If most tasks require extensions, find the root cause: TTL too short, work scope too large, slow provisioning procedure, or tasks not broken down sufficiently. Do not automatically raise maximum TTL just because users find it inconvenient.

Very short TTLs also have costs: more credential issuances, dependence on provisioning service availability, and potential operational interruption. Cost reduction should start with automation and narrowing tasks, rather than keeping permanent admin rights.

## 5. Where must TTL be enforced?

### 5.1. From request portal to target system

Typical access flow:

```mermaid
flowchart LR
    A[Request with purpose and TTL] --> B[Policy and approval]
    B --> C[Activate grant with expires_at]
    C --> D[Issue credential or open session]
    D --> E[Check at proxy or target system]
    E --> F[Expiration or early revocation]
    F --> G[Block access and verify outcome]
    G --> H[Store evidence]
```

The PAM portal manages decisions, but enforcement usually lives at proxies, target hosts, authentication services, databases, or coordinating components. Know which component reads `expires_at` and at what moment it checks.

Three layers need separate verification:

1. **New issuance:** after grant expiration, the grant cannot be exchanged for credentials or used to open new privileged sessions.
2. **Use of issued credentials:** old credentials do not continue producing privileged access past the deadline per design commitments.
3. **Ongoing activity:** sessions, connections, and long-running tasks have clearly specified handling.

Deleting a grant row in a central system typically solves only part of the first layer.

### 5.2. Constraining child credentials

A useful design principle:

```text
child_expires_at <= parent_grant_expires_at

credential_duration = min(
    credential_policy_max,
    parent_grant_expires_at - issuer_now
)
```

If remaining duration is non-positive, deny issuance. If a protocol or provider mandates a minimum duration longer than remaining time, do not issue a credential exceeding the deadline and pretend TTL is satisfied. Deny that issuance or use another enforcement mechanism capable of blocking at the deadline.

Parent–child relationships can span multiple layers: PAM grant → admin session → token for another service → temporary credential. If one layer permits creating long-lived credentials, the original grant's TTL can lose protective effect at downstream layers.

Deadline binding only handles **scheduled expiration**. When a grant is revoked early, child credentials with a valid `expires_at` may still be accepted unless corresponding inspection or revocation mechanisms exist.

### 5.3. Open sessions and long tasks

Distinguish the following events:

- Cannot log in again.
- Cannot send new privileged operations over an existing connection.
- Existing session is disconnected.
- Launched task is stopped or restricted from continuing.

These events do not automatically occur together. For example, if credentials are checked only at connection setup, credential expiration does not necessarily close an open connection. Processes spawned before TTL expiry can also continue running after the session ends.

Policy must define boundaries for each task type:

- For interactive commands: block new commands and disconnect sessions at the committed deadline.
- For approved background work: assign a dedicated workload identity with its own permissions, expiration, and logs; do not let processes silently retain full caller privileges.
- For operations difficult to interrupt mid-flight: permit starting only if sufficient time remains per operational rules, or design controlled handoff and completion mechanisms.
- For queued requests: check permissions at execution time, not only at enqueue time. A request arriving before the deadline but running after it is not automatically valid.

Closing a session does not equate to rolling back changes already written to the system. Restoring configurations, data, or resources must be handled by a separate workflow.

## 6. TTL expiration differs from early revocation

**TTL expiration** is end of validity according to a known deadline. **Early revocation** is termination ahead of schedule due to work completion, request cancellation, context change, or an incident.

Example: a grant has a 09:30 deadline, but anomalous access is detected at 09:08. Waiting until 09:30 to act defeats the purpose of emergency revocation.

A revocation flow may include:

1. Record revocation decision, acting person or mechanism, and reason.
2. Block activation, credential issuance, refresh, and opening new sessions from that grant.
3. Send requests to terminate sessions or invalidate permissions at relevant enforcement points.
4. Handle exposed credentials, including secret rotation if needed and safely executable.
5. Verify outcomes at target points; record components that could not be processed.

Do not assume every token can be revoked instantaneously. Tokens self-validated by recipients without querying central state may continue to be accepted until their expiration unless an additional enforcement layer exists. In design, state revocation latency or limits explicitly; do not use a "REVOKED" label in the management portal to mask a still-privileged connection.

If the target system loses connectivity, central revocation recording must still proceed. However, target enforcement outcome must be recorded as unverified or failed, with alerts and remediation workflows. Local expiration mechanisms at enforcement points reduce reliance on central notifications.

## 7. Extensions, refreshes, and re-grants

These three operations may look similar in the UI, yet carry different meanings:

| Operation | Purpose | Constraints to preserve |
|---|---|---|
| Credential refresh | Exchange short-lived credential within an active grant | New credential must not exceed grant's `expires_at` |
| Grant extension | Move the deadline of the current grant | Must be a new decision, obey limits, and preserve audit trail |
| New grant issuance | Create an access instance after a new decision | Do not auto-restore permissions from expired or revoked grants |

Do not use "still active" as a reason to automatically prolong access. Idle timeouts may reset upon activity, but the grant's absolute limit must hold unless a valid extension decision exists.

An extension policy should answer:

- When may an extension be requested?
- Is re-authentication or re-approval required?
- Is there a total continuous duration cap across multiple extensions?
- Do the change window or parent grant still allow the new deadline?
- If extension approval arrives after the grant expired, is it handled as a new grant or rejected?
- Do existing sessions and credentials actually pick up the new deadline?

Example: grant expires at 09:20. An extension request is submitted at 09:18 but not yet approved. Access still terminates at 09:20. Do not allow continued access just because a request is pending.

For workloads, obtaining new credentials is often automated. This does not mean workloads need unbounded admin rights. Each issuance must still rely on workload identity, permitted task, current context, and active grant or policy. A canceled task must remove the basis for further credential issuance.

## 8. Clocks, caches, and distributed failures

### 8.1. Clock skew

Two machines with skewed clocks can evaluate the same `expires_at` differently. Design must synchronize time, monitor skew magnitude, and define handling when clocks cannot be trusted.

For systems requiring early cutoff to avoid overrunning deadlines, a designed and verified safety margin can be applied:

```text
if enforcement_now + safety_margin >= expires_at:
    deny_privileged_action
```

This margin shortens actual usable time. It does not replace time synchronization and cannot cure unbounded skew. If a token validation library permits clock skew leeway after the deadline, factor that leeway into assessing the actual access window.

A process may use a monotonic clock to measure elapsed time, avoiding effects if the system clock is adjusted while running. Yet across restarts or inter-machine communication, deadlines still need comparison against an authoritative time source; never restart the TTL counter from scratch.

### 8.2. Permission caches

Caches must not extend the lifetime allowed by the original decision. For a cached grant entry:

```text
cache_expires_at = min(
    fetched_at + configured_cache_duration,
    grant_expires_at
)
```

Even when a cache entry has not yet been evicted from memory, authorization checks must still evaluate the deadline. An existing cache entry is not proof that access remains valid.

For early revocation, a cache may hold stale decisions until the next refresh. Acceptable latency, revocation signaling, and disconnect behavior must be defined. Do not equate "cache not expired" with "grant not revoked".

### 8.3. Scheduler and central service failures

Do not rely solely on a periodic job deleting permissions after TTL. If the job runs late, users can still exercise expired access.

Good design coordinates two things:

- **Enforcement:** decision or enforcement points check deadlines to reject expired access.
- **Cleanup and reconciliation:** remove lingering roles, close session resources, process leases, and verify target systems.

If mandatory conditions for granting or extending access cannot be verified, deny that grant or extension. For existing grants, disconnect behavior must be predefined: an enforcement point may continue honoring an already-verified decision until its local deadline if the risk model permits, but must never auto-extend because the central service is failing.

When the system recovers, reconciliation must use the original deadline. Replaying events, retrying calls, or restarting services must not turn an old grant into a new grant with a full TTL.

## 9. A readable illustrative policy

The YAML snippet below is a policy model for learning, not directly runnable configuration for a specific product:

```yaml
policy:
  purpose: restart-one-production-service
  subject_type: human
  resource_scope: production/service-a
  allowed_actions:
    - inspect_service_health
    - restart_service
  grant:
    starts_on: successful_activation
    activation_window_minutes: 10
    maximum_duration_minutes: 15
    hard_deadline: approved_change_window_end
    automatic_extension: false
  credentials:
    maximum_duration_minutes: 5
    must_not_outlive_grant: true
    refresh_requires_active_grant: true
  session:
    idle_timeout_minutes: 3
    absolute_deadline: grant_expires_at
    reject_new_commands_at_deadline: true
    disconnect_at_deadline: true
  extension:
    requires_new_decision: true
    maximum_continuous_duration_minutes: 30
  evidence:
    record_activation: true
    record_credential_issuance_without_secret: true
    record_expiry_enforcement: true
    record_revocation_result: true
```

Meaning of the policy:

- Operator can only inspect health and restart that exact service, without receiving admin rights across all machines.
- Up to 10 minutes to activate after approval; once activated, grant has up to 15 minutes and is also capped by the change window.
- Each credential has at most 5 minutes and must end no later than the grant.
- After 3 minutes of inactivity, the session may close early; continuous activity still cannot exceed the grant's deadline.
- Extension is a new decision. Valid extensions still cannot exceed the 30-minute continuous cap or other deadlines.

Fields `disconnect_at_deadline` and `must_not_outlive_grant` represent design requirements. Mark an implementation as compliant only when enforcement points genuinely support them and verification evidence exists. If that capability is absent, alter the architecture or clearly document the limitation for approvers to evaluate.

## 10. End-to-end example: restarting a production service

Minh needs to restart `service-a` to fix an error. The change ticket permits actions until 09:30. Policy enforces a max grant TTL of 15 minutes and max credential lifetime of 5 minutes.

| Timestamp | Event | Expected outcome |
|---|---|---|
| 09:00 | Minh submits request for the exact service | No privileged access yet |
| 09:02 | Approval completes; activation allowed before 09:12 | Permission only to activate within this window |
| 09:06 | Activation succeeds | Grant gets deadline 09:21 |
| 09:06 | First credential issued | Expires no later than 09:11 |
| 09:10 | Refreshes while grant is valid | New credential expires no later than 09:15 |
| 09:18 | Needs next credential | Deadline capped at 09:21, does not become 09:23 |
| 09:19 | Completes and verifies service is stable | Ends grant early, blocks further issuance, and handles session |
| 09:20 | Attempts to reuse previously obtained credential | Blocked per early revocation design, or remaining validity window must be recorded if architecture cannot enforce |

If not ended early, access must be blocked at 09:21 per scheduled expiration. If credential policy does not permit issuing a 3-minute lifetime at 09:18, that issuance is rejected or routed through another mechanism guaranteeing the deadline; do not silently issue another 5 minutes.

Suppose Minh created a new admin account at 09:17. The grant expiring at 09:21 does not automatically delete that account. This is why JEA must forbid creating long-lived access paths when the task only requires restarting a service, alongside monitoring permission changes. TTL limits how long the original privilege can be used; it does not automatically undo every effect that privilege produced.

## 11. When is TTL not enough?

The following situations require additional controls:

**Copied credentials:** a user retrieves a password from a vault and connects directly. If the password remains valid, closing the session on the PAM portal may not affect connections outside the portal. Mandatory proxies, network path restrictions, ephemeral credentials, or dependency-aware secret rotation may be required.

**Persistent privilege creation:** a short grant that allows adding login keys, creating service accounts, assigning roles, or scheduling recurring tasks can leave behind access paths past the deadline. Narrow permitted actions and reconcile permission changes.

**Tasks outliving the grant:** a background process or deployment task may survive past the interactive session. Execution identity, expiration, and cancellation behavior must be defined; do not treat disconnecting a session as stopping all processes.

**Standing administrative rights still present:** enabling JIT for one access path while leaving another direct admin path open leaves risk outside that TTL's scope. Inventorying and reducing standing privileges is a prerequisite for JIT to deliver practical effect.

**Emergency access:** break-glass accounts or workflows also need expiration, evidence, and post-use credential handling. Incident-response exceptions need explicit scope and accountability; they must not become an indefinite privilege path.

## 12. Evidence and operational metrics

An audit-useful access record should allow linking the entire decision and usage chain:

| Information group | Data needed |
|---|---|
| Identification | Grant ID, request ID, human or workload identity, resource, action set |
| Authorization basis | Purpose, change or incident ticket, policy version, approval decision |
| Timing | Request, approval, activation timestamps, `expires_at`, and deadline changes |
| Execution linkage | Session ID, credential or lease reference ID, relevant enforcement points |
| Termination | Expiration or revocation reason, command dispatch time, target confirmation, lingering errors |
| Verification | Timestamp and result confirming privileged access capability no longer exists |

Do not write password, private key, or token values into logs. Use reference IDs sufficient for correlation without exposing secrets. Session recordings and logs may contain sensitive data; they require separate read permissions and retention periods independent of grant TTL.

Useful metrics:

- Number of grants expired without verified completion of revocation or cleanup.
- Number of child credential issuances with deadlines exceeding the parent grant; for a design with this constraint, the target is zero violations.
- Duration from revocation decision to confirmation by each enforcement point; report unconfirmed cases separately.
- Number of access attempts after expiration, with actual outcomes at targets.
- Extension rate and total continuous privilege duration by task type.
- Number of cases where clock skew, cache, or connectivity errors affected expiration decisions.

Receiving a revocation confirmation and verifying inability to access are two different types of evidence. Good averages do not erase a single lingering overdue session; track worst-case tails and unclosed cases too.

## 13. Practice lab: proving access actually expires

Perform in an authorized test environment with a non-critical resource and narrow permissions. Set TTL short enough to observe while leaving enough time to record milestones. Do not alter clocks or stop control services on production systems for this exercise.

### 13.1. Preparation

1. Pick a safely testable privileged action, such as inspecting health of a test service.
2. Identify where grants are issued, where credentials are issued, and where permissions are enforced.
3. Document start milestone, deadline, expected behavior for open sessions, and any direct access paths.
4. Prepare logs containing reference IDs without collecting secret values in the report.

### 13.2. Scenarios to observe

| Scenario | Outcome to prove |
|---|---|
| Before activation | Cannot yet perform privileged action |
| Within lifetime | Only approved actions and resources work |
| Exactly at and after deadline | No new issuance or refresh based on expired grant |
| Reusing old credential after deadline | Rejected within the design's assurance scope |
| Keeping session continuously active | Activity does not shift the absolute deadline |
| Connection opened before deadline | Blocking or session disconnect works per policy |
| Grant canceled ahead of deadline | No further issuance; credential and session handling recorded |
| Pending extension request | No continued access solely from pending-approval state |
| Retrying old grant request | Does not restart TTL or create duplicate grants outside decision |
| Simulating central outage in lab | Enforcement point does not auto-extend known deadline |

Millisecond-level manual timing is not always possible. When verifying time boundaries, rely on server-side timestamps or test tooling suited to the environment. Note measurement accuracy and clock skew to avoid over-concluding from a single boundary test.

### 13.3. Recording results

For each scenario, save: initial conditions, test action, timestamp source, actual outcome, related log IDs, and pass/fail conclusion. If only a grant status change on the PAM portal was observed without testing at the target, explicitly mark it as **insufficient evidence of enforcement**.

A failed result must pinpoint the layer still allowing access: credential issuance, cache, open connection, target-side permission, or previously created task. This information helps fix the actual mechanism rather than just lowering the TTL number in the UI.

## 14. Common design mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Only displaying a countdown clock in the UI | Server still accepts access after deadline | Check time at an authoritative enforcement point |
| Deleting grants via scheduled job as sole mechanism | Delayed job lets access linger | Check `expires_at` on access decisions; reconcile to clean remainders |
| Issuing child credentials longer than grant | Actual access exceeds approved time | Cap credential deadline by grant or change access mechanism |
| Refresh auto-extends the grant | Short-lived credentials turn into continuous access | Keep grant deadline fixed across refreshes |
| Checking TTL only at login | Old connections can still operate past deadline | Define per-operation checks, session limits, and disconnect mechanisms |
| Recalculating TTL on system restart | Expired grants can resurrect | Persist absolute deadlines and recover from that data |
| Treating checkout expiration as password invalidation | Copied passwords still work | Verify at authenticator; coordinate rotation or path control |
| Closing session and assuming background tasks stopped | Special privileges or activities survive | Manage task identity and lifecycle separately |
| Setting ultra-short TTL with overly broad privileges | Still enough time to cause major impact | Combine TTL with JEA and restrict sensitive actions |

A TTL design achieves its purpose when it can answer with evidence: when access started, why it was granted for that interval, which component blocked it after the deadline, and what credentials, sessions, or activities remain to handle. The TTL number is a policy input; actual behavior at the point where privilege is used determines the protection boundary.
