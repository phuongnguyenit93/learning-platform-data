# Vendor time-boxed access: Granting time-bounded vendor access

## 1. Lesson objectives

Vendors often need system access for maintenance, diagnostics, or incident resolution. A 45-minute request should not leave behind an administrative account usable weeks later. In privileged access management, time limits must be enforced where privileges are issued, where connections are opened, and where working sessions are maintained.

After this lesson, learners will be able to:

- Describe a vendor access grant with clear start and end points.
- Distinguish the approved window, activation time, credential lifetime, and session lifetime.
- Design a short-lived authorization flow bound to an individual identity, task, and specific resources.
- Handle expiration, extensions, control-plane disconnections, and emergency revocation.
- Identify evidence demonstrating that privileges have genuinely terminated.

This lesson focuses on human vendor access. Automated tasks created during a session still require management, but a short-lived SSH or RDP session cannot be treated as a time-bounding mechanism for background jobs that a user might initiate.

## 2. What is time-boxed access?

**Vendor time-boxed access** is vendor access that is valid only within an approved time window, with defined work scope, identity, and resources. Once that window ends, the system must block further privilege usage according to designed policy, even if the user has not explicitly signed out.

A time-bounded grant can be represented by a tuple of values:

> Who, from which vendor, doing what work, on which resources, using which privileges, from when until when, through which access path?

Example:

> Engineer with identity `vendor-a:nguyen.an` is permitted to run a diagnostic command set on `app-prod-02`, through the PAM gateway, from 20:00–21:00 Vietnam time, supporting change ticket `CHG-4812`.

Information like "system support this month" is insufficient to define an enforceable privilege. It fails to specify which sessions are permitted, which hosts are in scope, which privileges are required, and when access must end.

Time limits complement least privilege; they do not replace least privilege. Domain-wide administrative rights for ten minutes can still cause severe impact. A sound design narrows multiple dimensions simultaneously:

| Constraint dimension | Question to answer | Example |
|---|---|---|
| Identity | Exactly which person is allowed? | A verified engineer, not a shared vendor company account |
| Resources | Which targets may be touched? | Two hosts listed in the approval |
| Actions | What work may be performed? | Read logs and run diagnostics, not modify IAM |
| Time | When do privileges start and end? | One hour inside a maintenance window |
| Access path | Which control point does it traverse? | Session brokered via PAM |
| Conditions | What must remain true at use time? | Ticket remains valid, internal sponsor remains accountable |

A vendor's contract term is only an outer boundary. It does not automatically grant continuous administrative privileges to everyone at that vendor.

## 3. Clocks that must be distinguished

A system typically involves multiple time concepts. Collapsing them into a single "timeout" field easily creates control gaps.

### 3.1. Approval window

This is the interval authorized by the organization for a task:

- `approved_start`: earliest point at which activation is permitted.
- `approved_end`: latest point at which privileges are allowed to exist under that approval.

Approving at 10:00 for a 20:00–21:00 window does not mean the engineer is allowed to access systems starting at 10:00.

### 3.2. Activation time and grant expiration

A **grant** is a concrete issuance of privilege. It has its own identifier, ties to a request, and activates after required checks pass.

Suppose the window is 20:00–21:00 and maximum grant duration is 30 minutes. If the engineer activates at 20:40, the grant must end no later than 21:00, not 21:10.

The rule can be expressed as:

```text
grant_end = min(
    approved_end,
    activated_at + maximum_grant_duration,
    vendor_eligibility_end,
    other_applicable_hard_deadlines
)
```

Inapplicable milestones need not appear in the calculation. If the calculated deadline is not in the future relative to current time, deny activation.

Re-establishing a connection must not reset the grant's absolute deadline. Without this constraint, a user could prolong privileges by repeatedly disconnecting and reconnecting.

### 3.3. Credential or token lifetime

A credential may be a checked-out password, token, short-lived certificate, or another authentication artifact. Its lifetime is how long it may be accepted for its intended purpose.

Avoid two false inferences:

- Credential expiration does not guarantee all previously authenticated sessions close.
- Inability to check out a credential again does not mean an already exposed credential is no longer usable.

If a credential is issued for a grant, its lifetime should not exceed `grant_end`. If an authentication mechanism cannot satisfy that, compensating revocation or isolation measures must exist, and remaining usability time must be measurable.

For certificates or self-verifying tokens, immediate revocability depends on validation design and enforcement points. Do not record "revoked" simply because a row in a central database changed status.

### 3.4. Absolute session lifetime

This is the maximum duration a single session may exist. Even a user continuously typing commands remains subject to an absolute limit.

For instance, a session opened at 20:55 must not extend to 21:55 simply because the default session timeout is one hour, if the grant ends at 21:00.

```text
session_end = min(
    grant_end,
    session_started_at + maximum_session_duration
)
```

If a resource does not support closing sessions on time, evaluate an intermediary enforcement point or alter the operational model. Do not promise time-bounding capabilities that the actual access path cannot enforce.

### 3.5. Idle timeout

Idle timeout ends a session when no activity counted as valid by the system occurs for a set interval. It handles abandoned sessions, but it does not replace an absolute deadline.

A data stream, heartbeat, or continuous output may be counted differently from human interaction by a given product. The definition of "idle" must be verified on the specific access path.

### 3.6. New session cutoff

A cutoff time for accepting new sessions may be set before grant expiration so users have time to wrap up work. For example, stop opening new sessions at 20:50 while the grant ends at 21:00.

This is a separate policy. It neither extends the grant nor implicitly guarantees running work will finish before expiration.

## 4. Time must have consistent meaning

Absolute timestamps should be stored in a standard format with explicit offset, then displayed in the user's time zone. The example below is illustrative data only:

```text
Window in Vietnam: 27/11/2026, 20:00–21:00, UTC+07:00
Corresponding stored timestamps: 2026-11-27T13:00:00Z–2026-11-27T14:00:00Z
```

A standalone string "20:00–21:00" indicates neither date nor time zone. When vendors operate in other countries, ambiguity can cause premature access or late revocation.

A useful convention for privileges is a half-open interval:

```text
approved_start <= current_time < grant_end
```

At exact `grant_end`, the privilege is already expired. Apply the same convention at decision points, credential issuers, and session enforcers.

Distributed components require clock synchronization and skew monitoring. If a gateway lags by three minutes, logging "expired on time" at the control server does not prove the gateway stopped permitting access.

When converting an absolute deadline into a local timer, account for clock adjustments or process restarts. Monotonic clocks may track elapsed duration within a process, while persistent absolute deadlines remain required for recovery. Never re-initialize the entire TTL after every service restart.

If a design tolerates clock skew or a buffer interval, document its impact on access boundaries. Buffers must not become unapproved bonus time.

## 5. What should a grant record contain?

An operationally complete record should connect business requests to technical privileges. The YAML example below is a conceptual model for this lesson, not configuration for a specific PAM product.

```yaml
grant_id: VG-2026-184
request_id: VR-2026-4812
change_id: CHG-4812
policy_revision: 7

subject:
  identity: vendor-a:nguyen.an
  vendor_id: vendor-a
  internal_sponsor: operations-owner

scope:
  resources:
    - app-prod-02
  allowed_actions:
    - read_application_logs
    - run_approved_diagnostics
  access_path: managed-pam-gateway

approval:
  approved_start: "2026-11-27T13:00:00Z"
  approved_end: "2026-11-27T14:00:00Z"
  approved_by: application-owner
  purpose: "Error diagnostics under ticket CHG-4812"

activation:
  activated_at: "2026-11-27T13:40:00Z"
  expires_at: "2026-11-27T14:00:00Z"

session_policy:
  maximum_session_minutes: 20
  idle_timeout_minutes: 5
  terminate_at_grant_end: true
  warn_before_end_minutes:
    - 10
    - 2

closure:
  require_session_verification: true
  require_entitlement_verification: true
  require_credential_cleanup_evidence: true
```

Key takeaways from the example:

- The grantee is an individual identity traceable back to the vendor.
- The privilege is tied to a task and an internal sponsor.
- Activating at 20:40 does not shift the 21:00 deadline.
- The action list expresses policy intent; the real system must map each intent to technical controls.
- Flags in YAML merely describe requirements. They do not prove session closure or credential cleanup executed.

If the same target account is used by multiple grants, maintain session mapping and scope revocation appropriately. Removing group membership or rotating a shared account's password can disrupt other legitimate tasks. Prefer per-identity or per-grant privilege isolation where feasible.

## 6. Operational flow from request to privilege closure

### Step 1: Intake a specific request

The vendor or internal contact declares the operator, reason, target, required privilege level, timeframe, and related ticket. Requests like "all production hosts for ad-hoc checks" must be narrowed before granting.

Verify that the engineer's identity remains authorized to represent the vendor. Someone who switched projects or left the company must not continue receiving privileges merely because the vendor contract remains active.

### Step 2: Approve scope and time

The resource owner or authorized party approves the task and duration. The approver role must be sufficiently independent from the requester per organizational policy.

Assess whether the work can realistically finish within the proposed window. A task likely taking two hours should not be disguised as a "ten-minute access" request followed by repeated extensions.

### Step 3: Just-in-time activation

When the user begins, the system re-verifies identity, current access conditions, and request validity. Earlier approval does not substitute for checks at time of use.

Depending on design, activation may include step-up authentication, issuing short-lived credentials, adding temporary entitlements, or enabling gateway session launch. Calculate `grant_end` before issuing any access capability.

If an activation step fails after privileges were provisioned on the target, perform compensating cleanup and verify privilege removal. Do not let an "activation failed" status conceal an entitlement lingering outside the control plane.

### Step 4: Usage through a controlled path

Each session launch checks that the grant remains valid, the target is in scope, and mandatory conditions still hold. Direct access paths bypassing PAM must be prevented by system architecture.

Session monitoring must correlate vendor identity, target identity, grant, and task. If the gateway uses a managed credential to log in on behalf of the user, the human controlling the session must remain traceable.

### Step 5: Pre-expiration warnings

Pre-expiration notices help the engineer stop initiating new changes, save outputs, and transition into safe closure. Warnings should show the grant's actual deadline, not merely a resettable timer.

If the user needs more time, they submit an extension request per the workflow described below. Work in progress does not automatically create a right to continue.

### Step 6: Enforcing expiration

At expiration, the system rejects any new issuances under that grant, handles active sessions per policy, and revokes related privileges or credentials.

Cleanup actions may run in parallel, but completion status must rest on actual results at each layer. A communications-level success on a revoke command is insufficient to conclude revocation completed.

### Step 7: Reconciliation and closure

Afterward, compare desired state against observed state at enforcement points and target resources. Mark closed only when evidence meets policy requirements.

A request completed from a business standpoint may still have technical revocation failures. Represent these two facts separately so failures do not vanish upon ticket closure.

## 7. Tracking lifecycle without hiding revocation failures

Approval lifecycle can be separated from enforcement health:

```mermaid
flowchart TD
    A[Request] --> B[Approved]
    B --> C[Activate grant]
    C --> D[Active]
    D --> E[Expired or early revocation]
    E --> F[Block new grants and clean up privileges]
    F --> G{Verification complete?}
    G -->|Yes| H[Close and retain evidence]
    G -->|No| I[Revocation error: alert and reconcile]
    I --> F
```

The crucial point is that privileges expire under policy immediately upon reaching the deadline, even while technical cleanup is still processing. On failure, the system must express both simultaneously:

```text
authorization_state = EXPIRED
enforcement_state = REVOCATION_FAILED
```

Do not leave privileges treated as valid simply because cleanup is unfinished. Nor claim full revocation while a session remains alive.

A background worker requires bounded retries and durable reconciliation. Revocation operations should be idempotent: requesting to close an already closed session or delete an expired entitlement must not recreate privileges or corrupt state. Cases where privileges are confirmed absent must be distinguished from cases where state cannot be queried.

## 8. Expiration must be enforced across multiple layers

| Layer | Action to execute | Evidence to observe |
|---|---|---|
| Request / PAM portal | Stop activations, checkouts, or new sessions from old grant | Post-deadline requests denied with clear reason |
| Gateway or broker | Terminate grant-managed sessions, stop forwarding corresponding traffic | Session closed and no forwarding capability remains for grant |
| Target-side privileges | Remove temporary roles, groups, entitlements, or accounts per design | Read back target state and run authorized verification checks |
| Credentials | Revoke tokens, cancel leases, or rotate secrets if needed | Evidence old mechanism is no longer accepted within verification scope |
| Spawned tasks | Inventory and handle jobs, processes, or delegations created in session | Reconciliation result and clear handover owner |

Not every environment uses all five mechanisms identically. What is required is a map showing where each granted capability was bounded and revoked.

### 8.1. Disabling an account does not guarantee session termination

A service may check account status only at login time. An already authenticated session may continue existing until another mechanism closes it.

Verify both new session creation and existing sessions. Likewise, removing a user from a group does not guarantee cached privileges or active security contexts disappear immediately.

### 8.2. Rotating a password does not remove every created capability

Changing a password may block new logins with the old password, but it does not automatically remove a separate API key, open session, additionally created credential, or scheduled task.

A least-privilege design should prevent the vendor from creating unapproved persistence mechanisms. If the task genuinely requires creating a service identity, that identity must have its own owner, policy, and provisioning workflow.

### 8.3. Closing a tunnel does not roll back changes

When a tunnel closes, configuration changes already applied persist. Remote tasks already handed off to the operating system may also keep running.

Therefore, time-boxing access controls continued interactive capability, not change control, rollback, or post-session job oversight. Decide safe termination rules beforehand: stop the task, transfer it to internal operations, or migrate to an approved automation mechanism.

## 9. Extensions are new authorization decisions

Extensions must be evaluated using current information: what work remains, why it ran late, whether scope changed, who is accountable, and what the new deadline is.

An extension flow may retain the current grant if the platform supports safe updates, but it must leave an audit trail of the new decision. Record the prior version, old deadline, new deadline, approver, and effective time.

Key principles:

- Vendors do not extend their own privileges.
- A pending extension request does not pause the expiration clock.
- An extension approved after a grant expires does not automatically resurrect the old session.
- If re-issuance is needed post-expiration, perform a fresh activation with current checks.
- Time extensions do not implicitly add resources or actions.
- An emergency revocation event takes precedence over routine extensions.

### 9.1. Avoiding races between extensions and revocation jobs

Suppose grant version 7 expires at 21:00. A job is scheduled to revoke this version. At 20:58, an authorized approver approves version 8 extending until 21:15.

If the old job does not check versions, it may strip the newly extended privilege. Conversely, if extension handling lacks controls, it may re-enable privileges after an emergency revocation decision.

Use atomic state updates or equivalent version checking. The revocation job must compare the current record before acting. An active revocation flag must not be cleared by a routine extension operation.

After extension, push the new deadline to the exact enforcement points and collect acknowledgment. Updating the deadline to 21:15 in the UI while the gateway still holds 21:00 represents an incomplete update.

If credentials or sessions need extending, use a platform-supported mechanism. Updating a database column does not give an already signed certificate a new expiration.

## 10. Policies when components fail

### 10.1. Losing connectivity to the controller

Enforcement points should know the expiration of managed sessions without relying solely on a single central close command.

If the controller loses connectivity at 20:59, a gateway that already received a 21:00 deadline needs appropriate local expiration behavior. Do not silently extend because the server is unreachable.

For new privilege issuances, if approval or revocation status cannot be verified, deny according to the chosen design. If the organization has an emergency access flow, that flow must have its own identity, deadline, approval, and evidence.

### 10.2. Gateway restarts

Upon recovery, the gateway must fetch active grants, absolute deadlines, and current revocation state before allowing reconnection. Do not treat a reconnect as a brand-new unrelated session and grant a fresh duration.

If insufficient data exists to verify whether a session remains permitted, do not continue based on stale unverifiable records.

### 10.3. Target unresponsive to revocation commands

An API timeout does not tell you whether the operation occurred. Re-read state where possible, use idempotency keys if supported, and retry per policy.

While unverified, status must indicate incomplete revocation. Related access paths may need isolation via another pre-designed enforcement point. Isolation must not open an uncontrolled administrative bypass.

### 10.4. Expiring mid-change with potential disruption

Handling must be defined prior to the work window. Options include preparing rollback steps, internal handover, or requesting a sufficiently longer window upfront.

Avoid designing an open-ended "grace period until done". If a cleanup-only interval exists, it must be included in the approval, carry an explicit limit, and enforce corresponding restrictions. If the platform cannot enforce cleanup-only mode, do not describe it as a technical guarantee.

## 11. Pseudocode for decisions and reconciliation

The following snippets express control intent, not production-ready implementation code. Real systems still require transactions, message authentication, error handling, concurrency control, and data protection.

### 11.1. Checks before opening a session

```text
function authorizeNewSession(request, grant, now):
    require request.subject == grant.subject
    require request.resource in grant.approvedResources
    require request.action within grant.approvedActions
    require grant.approvalIsValid
    require grant.activationIsComplete
    require grant.revokedAt is absent
    require grant.start <= now
    require now < grant.end
    require currentConditionsAreSatisfied(request, grant)

    sessionEnd = min(grant.end, now + policy.maximumSessionDuration)
    require sessionEnd > now

    return Decision(
        allow = true,
        grantId = grant.id,
        grantRevision = grant.revision,
        absoluteSessionEnd = sessionEnd
    )
```

Authorization decisions must bind to the corresponding session creation. Do not check at 20:59 and let a queued job spawn a session after 21:00 without re-checking.

### 11.2. Deadline and revocation reconciliation

```text
function reconcileGrant(grantId, now):
    current = loadCurrentGrant(grantId)

    if current.isRevoked or now >= current.end:
        denyNewUse(current.id)

        closeManagedSessions(current.id)
        revokeEntitlementsOwnedByGrant(current.id)
        cleanupCredentialsOwnedByGrant(current.id)

        observed = verifyActualState(current.id)

        if observed.allRequiredControlsSatisfied:
            recordEnforcementComplete(current.id, observed)
        else:
            recordEnforcementIncomplete(current.id, observed)
            alertResponsibleOwner(current.id)
            scheduleBoundedRetry(current.id)
```

"Bounded retry" means bounding per-attempt scope, total time, and frequency; it does not mean abandoning residual privileges after retries exhaust. When automation cannot resolve the issue, escalate to incident coordination and track until resolved.

If the same technical privilege serves multiple valid grants, the revocation function must understand ownership relationships. Do not delete a shared resource solely because one grant expired.

## 12. Complete operational walkthrough

A vendor engineer needs to read logs and run diagnostics on a production server. The approved window is 20:00–21:00 Vietnam time. Max grant is 30 minutes; max session is 20 minutes; idle timeout is 5 minutes. These numbers illustrate the calculation only, not universal recommendations for every organization.

| Time | Event | Expected outcome |
|---|---|---|
| 19:55 | Engineer attempts activation | Denied because window has not started |
| 20:40 | Activates after authentication and condition checks | Grant ends at 21:00 |
| 20:42 | Opens diagnostic session | Session deadline is 21:00, as it precedes 21:02 |
| 20:50 | Pre-expiration warning | User sees 10 minutes remaining |
| 20:57 | Submits extension request | Grant retains 21:00 deadline while unapproved |
| 21:00 | No new approval yet | Block new issuance, handle session, revoke privileges |
| 21:01 | Check actual state | Record per-layer results, alert if privileges remain |
| 21:05 | Time extension approved | Valid re-activation required; old session not auto-resumed |

If the engineer disconnects at 20:48 and returns at 20:56, the old grant still expires at 21:00. A validly reopened session has at most four minutes left, not a fresh 20 or 30 minutes.

If work finishes at 20:47, the user can end the grant early. Early termination must trigger the same revocation and verification flow, not merely switch a ticket status to "done".

If operations detects out-of-scope behavior at 20:46, they can revoke immediately. The approved interval is an upper bound on privilege, not a guarantee of retaining access until the hour ends regardless of conditions.

## 13. Evidence and metrics to collect

Logs must answer: who was approved, who actually used it, which privileges were used, on which targets, until when, and how privileges terminated.

An evidence chain may include:

- Request, purpose, internal sponsor, and approval decision.
- Activation timestamp, computed deadline, policy revision, and grant revision.
- Session identifier, target, start and end timestamps.
- Warning, extension, denial, and early revocation events.
- Sent revocation commands, returned results, and re-observed state.
- Credential, entitlement, and session cleanup evidence per model used.
- Residual errors, accountable handlers, and remediation outcomes.

Do not place raw passwords, tokens, or secrets in logs. Records should use identifiers or references sufficient to link events without creating another leak source.

An illustrative privilege-closure event:

```json
{
  "event": "vendor_grant_enforcement_completed",
  "grantId": "VG-2026-184",
  "subjectId": "vendor-a:nguyen.an",
  "approvedEnd": "2026-11-27T14:00:00Z",
  "trigger": "absolute_expiry",
  "lastManagedSessionClosedAt": "2026-11-27T14:00:01Z",
  "entitlementRemovalVerifiedAt": "2026-11-27T14:00:02Z",
  "credentialCleanupVerifiedAt": "2026-11-27T14:00:02Z",
  "verificationCompletedAt": "2026-11-27T14:00:03Z"
}
```

This example shows enforcement latency; it does not prove access was blocked at exactly 14:00:00 at every layer. If zero post-deadline usability is required, design enforcement points with local expiration and verify that behavior rather than relying solely on post-expiration cleanup sweeps.

Useful metrics include percentage of grants closed with complete evidence, revocation failure count, sessions surviving past expiration, time from expiration to final verification, extension count, and access paths outside grants.

When measuring latency, specify whether you measure the moment privileges actually stopped or when the system observed the result. Those two points can differ. Do not exclude missing-data cases from the sample in a way that makes success rates look artificially better.

## 14. Common mistakes and how to recognize them

| Mistake | Why it creates risk | Design fix |
|---|---|---|
| Granting accounts with expiration dates while ignoring sessions | Open sessions can remain usable | Control session duration and verify termination |
| Using idle timeout as the sole limit | Continuous activity keeps privileges longer than approved | Add an absolute deadline bound to the grant |
| Calculating a new TTL on every reconnect | Can extend privileges indefinitely | Preserve absolute deadline across all reconnects |
| Allowing auto-extension when work is unfinished | Approval loses meaning | Create a new decision with justification, approver, and new deadline |
| Updating state only inside PAM | Privileges on targets or gateways may remain unremoved | Reconcile each enforcement point |
| Waiting for periodic sweeps to block privileges | Privileges persist between expiration and the next sweep | Enforce deadlines at access points; use sweeps to detect and fix drift |
| Logging "revoked" on API timeout | Actual state is unknown | Record unverified and re-read state |
| Using one shared identity for the whole vendor | Hard to trace and revoke per person | Bind access to individual identities |
| Closing tunnel and assuming work stopped | Background jobs and changes persist | Include handover steps or inventory spawned tasks |
| Treating an active contract as always-valid privilege | Standing privileges exceed task needs | Separate eligibility from per-task grants |

## 15. Scenario exercises

### Scenario 1: Late activation

A window is approved from 09:00 to 10:00. Max grant is 40 minutes, max session is 30 minutes. The engineer activates at 09:45 and opens a session at 09:50.

**Analysis:** Grant deadline is 10:00, earlier than 10:25. Session deadline is also 10:00, earlier than 10:20. The user does not receive a full 40 minutes simply due to activating late.

### Scenario 2: Unresponsive approver

The grant expires at 22:00. The vendor requests 20 more minutes at 21:59, but the approver only responds at 22:03.

**Analysis:** The old grant still expires at 22:00. Following the new decision, the system re-issues or re-activates under current policy. Do not alter logs to make it appear privileges remained continuous across the deadline.

### Scenario 3: Partial revocation failure

PAM stopped issuing new sessions and the gateway closed the session, but the API to remove the role on the target times out.

**Analysis:** Insufficient evidence for full closure. Record incomplete revocation status, reconcile the role, and check remaining feasible access paths. Gateway closure reduces exposure along that path but does not prove the target role disappeared.

### Scenario 4: Background task still running

The engineer launches a data-inspection task at 20:58. The grant expires at 21:00; the session closes, yet the task keeps running.

**Analysis:** The system may have bounded the session properly without addressing task lifecycle. Determine whether the task was approved, who takes over ownership, and what privileges persist. If tasks must run independently, use a separately managed operational mechanism instead of implicitly extending human privileges.

### Scenario 5: Stale revocation job meets newer grant

A revocation job for version 3 arrives late after version 4 was validly approved.

**Analysis:** The job must check current state and version before acting. If version 4 is active, reconcile against version 4; if an emergency revocation occurred, the revocation decision must remain in force. All transitions require evidence of ordering and outcomes.

## 16. Completion criteria for a time-boxed design

An explainable and verifiable design must fully answer the following questions:

1. Can the exact individual identity, scope, and task of every grant be identified?
2. Does every grant have an absolute deadline immune to resets from reconnects, token refreshes, or restarts?
3. Where are new issuances, active sessions, entitlements, and credentials bounded?
4. Do extensions have separate decisions, new deadlines, and race handling against revocations?
5. When the controller or resource fails, does the system preserve promised limits?
6. Is revocation confirmed by observed actual state rather than solely by sent requests?
7. How are tasks and access capabilities spawned during sessions inventoried and handed over?

The objective of vendor time-boxed access is to make duration an enforceable and verifiable attribute of privilege. Approval sets the boundary; activation binds that boundary to a grant; access points enforce the boundary; reconciliation provides evidence that access capability has ended.
