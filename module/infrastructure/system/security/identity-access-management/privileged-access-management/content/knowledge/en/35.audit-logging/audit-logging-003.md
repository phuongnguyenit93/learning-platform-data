# Privilege Revocation Logs

## 1. Purpose of Privilege Revocation Logs in PAM

Privilege revocation is the process of removing the ability to use an already-granted privilege. In a Privileged Access Management (PAM) system, this may include removing a member from an administrative group, ending a JIT grant, blocking vault credential retrieval, revoking tokens, invalidating old credentials, or terminating an open administrative session.

Privilege revocation logs record who requested revocation, whose privilege is being revoked, on which resource, for what reason, how far the system progressed, and what evidence shows the privilege can no longer be used. This forms part of the lifecycle of inventory, bounded privilege granting, usage, revocation, and evidence retention.

For example, an engineer is granted database administrative privileges for 30 minutes to resolve an incident. When the time expires, PAM sends a privilege removal request. An `HTTP 202` record from the API only proves the request was accepted. It does not prove the privilege was removed at the database, the authorization cache updated, or open SQL sessions were terminated.

Therefore, the question to answer is not merely “was the revocation API called?”, but also “by what time, within what scope, was the privilege no longer usable, and on which source is that conclusion based?”.

After this lesson, learners should be able to:

- Distinguish revocation request logs, execution logs, and effectiveness verification logs.
- Design records containing sufficient identifiers, timestamps, scope, outcomes, and evidence links.
- Track asynchronous revocations, partial revocations, retries, and late-arriving events.
- Reconcile privilege grants against revocations for administrative accounts, service accounts, and privileged sessions.
- Detect cases where the system reports completion while the privilege remains usable.

## 2. Distinguishing Things Commonly Lumped Together as “Revoked”

### 2.1. Revoking a Grant Differs from Revoking All Access Capability

A subject may have multiple paths receiving the same privilege. Deleting JIT grant `grant-731` does not mean deleting permanent administrative rights for that same person from another group. Similarly, blocking retrieval of a new password from the vault does not make the user forget a password received earlier.

Logs must specify the exact revocation target: a grant, a membership, a credential version, a token, a session, or all privileges within the scope of an orchestration request. When concluding on effective privileges, the system must evaluate relevant grant paths within the declared scope.

| Recorded Action | Obtainable Evidence | What Is Not Proven by That Action Alone |
|---|---|---|
| Close JIT grant in PAM | Grant state transitions to inactive | Membership on the target system was deleted |
| Remove membership on target system | Querying back shows membership absent | No other role grants the same privilege; old sessions changed privileges |
| Block vault checkout | A new checkout request is denied by policy | Previously checked-out credentials can no longer be used |
| Invalidate old credential | Target system rejects credential/version within check scope | Previously created tokens or sessions have expired |
| Request session termination | Gateway received session close request | All direct connections or non-gateway sessions also closed |

### 2.2. Four Layers of Outcomes

Evidence can be organized into four layers:

1. **Request:** a policy, operator, or scheduler generates the revocation request.
2. **Execution:** the connector sends the command and receives a response from a control point.
3. **Application:** the target system reports the change state has been applied.
4. **Effectiveness verification:** a predefined check confirms the privilege can no longer be used within the check scope.

Not every system provides all four layers. When verification sources are missing, record `NOT_VERIFIED` or `UNKNOWN`, along with the reason and next check time. Do not inflate certainty levels just to make a dashboard look green.

Even a rejected probe needs accurate interpretation: network errors, wrong test passwords, or non-existent resources do not prove the revocation policy worked. Results must distinguish authorization denial, authentication failure, connection error, and failure of the check itself.

## 3. Triggers That Must Be Recorded

Revocation can originate from many situations:

- Expiration of a JIT/JEA window or completion of an approved work session.
- Personnel offboarding, role transfer, or contract expiration.
- Resource owner closing a work request early.
- Detection of suspected compromise of an account, credential, or device.
- Approval cancellation, policy change, or discovery of an over-scoped grant.
- Ending break-glass usage and returning the system to normal controls.
- Invalidating old credentials after a verified rotation cycle.
- Reconciliation discovering lingering privileges after an earlier revocation.

Use a stable `reason_code` for querying, alongside a short description field when needed. Examples include `JIT_EXPIRED`, `ROLE_CHANGED`, `INCIDENT_CONTAINMENT`, `MANUAL_EARLY_CLOSE`, or `RECONCILIATION_REPAIR`. These are illustrative codes designed by the organization, not a mandatory standard set.

For emergency revocations, logs must link the incident, the triggering person or policy, and the basis for invoking emergency authority. An emergency containment action should not be forced to wait for an approval outside the organization's authorized response procedure. However, bypassing normal steps must leave an audit trail and an accountable person.

## 4. Data Design for a Revocation Event

### 4.1. Key Field Groups

| Group | Illustrative Fields | Meaning |
|---|---|---|
| Event identification | `event_id`, `event_type`, `schema_version` | Distinguish events and interpret schema properly |
| Business linkage | `revocation_id`, `grant_id`, `request_id`, `incident_id` | Connect revocation to grant, work item, and incident |
| Acting subject | `actor.id`, `actor.type`, `initiator.id` | Distinguish executing service from initiating person or policy |
| Revoked subject | `subject.id`, `subject.type`, `tenant_id` | Identify the exact person, workload, or service account |
| Scope | `resource.id`, `entitlement.id`, `control_point`, `scope` | Specify which privilege, on which resource, and where |
| Timestamps | `occurred_at`, `observed_at`, `ingested_at` | Separate occurrence, observation, and log receipt |
| Execution | `attempt_id`, `attempt_number`, `operation`, `result` | Distinguish a single call from the outcome of the overall request |
| Effectiveness | `effectiveness.status`, `verification_method`, `verified_at` | State verification level and how it was verified |
| Evidence | `evidence_refs`, `source_event_id`, `source_system` | Locate responses, states, and source events |
| Exceptions | `error_code`, `remaining_actions`, `next_check_at` | Indicate unfinished work and remediation path |

Not every event needs every field. For example, `verified_at` must remain empty before verification; `grant_id` may not exist when handling a standing privilege not managed by grants. In that case, a specific entitlement or membership identifier is needed for reconciliation.

### 4.2. Stable IDs Matter More Than Display Names

Account names and group names can be renamed or reused. A log containing only `admin1` makes it hard to prove which account it referred to in an incident months earlier. Store immutable IDs if provided by the source, domain or tenant, and display name at the time of the event.

For shared accounts, preserve the link between human identity, grant request, checkout event, and access session. Logging only “root was revoked” cannot identify who used the privilege or which copies of the credential might still exist.

For workloads, distinguish a service account from a specific workload instance. Removing privileges from a stopped instance does not prove that a newly launched instance sharing the same service identity has lost access.

### 4.3. Separate Orchestration Status from Effectiveness Status

`workflow.status` answers “which step is the orchestrator on?”. `effectiveness.status` answers “what is known about the usability of the privilege?”. These two fields do not replace one another.

For example:

```json
{
  "workflow": { "status": "VERIFYING" },
  "effectiveness": {
    "status": "NOT_VERIFIED",
    "reason": "TARGET_STATE_NOT_YET_OBSERVED"
  }
}
```

A connector that finishes sending a command can still leave the request awaiting verification. Conversely, if the target system confirms the privilege was already absent beforehand, the revocation can be recorded as desired state already achieved without re-executing the change.

## 5. Example Log Chain for a JIT Grant

Suppose an engineer receives `grant-731`, permitting administration of `db-prod-07` via temporary membership and a session managed by the PAM gateway. The defined revocation scope includes removing this membership, blocking new checkouts under the grant, and terminating session `sess-920`. All IDs below are illustrative only.

### 5.1. Revocation Request

```json
{
  "schema_version": 1,
  "event_id": "evt-revoke-001",
  "event_type": "pam.revocation.requested",
  "occurred_at": "2026-11-27T03:30:00.000Z",
  "revocation_id": "rev-482",
  "grant_id": "grant-731",
  "initiator": { "id": "jit-expiry-policy", "type": "POLICY" },
  "actor": { "id": "pam-scheduler", "type": "SERVICE" },
  "subject": { "id": "person-184", "type": "HUMAN" },
  "tenant_id": "tenant-example",
  "resource": { "id": "db-prod-07", "type": "DATABASE" },
  "reason_code": "JIT_EXPIRED",
  "scope": {
    "entitlement_id": "ent-db-maintenance",
    "membership_id": "member-temp-731",
    "session_ids": ["sess-920"],
    "checkout_scope": "grant-731"
  },
  "workflow": { "status": "REQUESTED" },
  "effectiveness": { "status": "NOT_VERIFIED" }
}
```

This event carries no credentials, access tokens, or SQL command text. It identifies the work scope and starting point for linking subsequent steps.

### 5.2. API Accepting an Action

```json
{
  "schema_version": 1,
  "event_id": "evt-revoke-002",
  "event_type": "pam.revocation.action.accepted",
  "occurred_at": "2026-11-27T03:30:00.450Z",
  "revocation_id": "rev-482",
  "action_id": "action-membership",
  "attempt_id": "attempt-membership-1",
  "attempt_number": 1,
  "control_point": "database-identity-api",
  "operation": "REMOVE_MEMBERSHIP",
  "result": "ACCEPTED",
  "provider_operation_id": "provider-op-619",
  "effectiveness": { "status": "NOT_VERIFIED" }
}
```

An acceptance response is not an effectiveness result. Actions to block checkout and close the session must each have their own `action_id` belonging to this `revocation_id`. Do not use a single database success response to represent the outcome of all three control points.

### 5.3. Summary After Verification

```json
{
  "schema_version": 1,
  "event_id": "evt-revoke-009",
  "event_type": "pam.revocation.verified",
  "occurred_at": "2026-11-27T03:30:08.200Z",
  "revocation_id": "rev-482",
  "grant_id": "grant-731",
  "workflow": { "status": "COMPLETED" },
  "effectiveness": {
    "status": "VERIFIED_FOR_DECLARED_SCOPE",
    "verified_at": "2026-11-27T03:30:08.200Z",
    "checks": [
      {
        "action_id": "action-membership",
        "method": "TARGET_MEMBERSHIP_READ",
        "result": "MEMBERSHIP_ABSENT",
        "evidence_ref": "evidence://rev-482/membership-read"
      },
      {
        "action_id": "action-checkout",
        "method": "GRANT_SCOPED_AUTHORIZATION_CHECK",
        "result": "CHECKOUT_DENIED_BY_POLICY",
        "evidence_ref": "evidence://rev-482/checkout-check"
      },
      {
        "action_id": "action-session",
        "method": "GATEWAY_SESSION_STATE_READ",
        "result": "SESSION_TERMINATED",
        "evidence_ref": "evidence://rev-482/session-state"
      }
    ],
    "limitations": ["DIRECT_CONNECTIONS_OUTSIDE_DECLARED_SCOPE_NOT_CHECKED"]
  }
}
```

`evidence://` is an illustrative reference notation; in implementation, replace it with identifiers from an access-controlled evidence store. The summary event should be derived from retrievable source results, not merely from a `success=true` flag in an orchestration function.

The conclusion here is bounded to the declared scope. If the business requirement is “this person no longer has database administrative privileges by any path,” the scope must be broader, covering direct privileges, other groups, inherited roles, and related access paths. You cannot expand the conclusion simply by changing a status label.

## 6. Lifecycle Model and Handling Partial Revocation

An illustrative orchestration model:

```mermaid
flowchart TD
    A[Revocation requested] --> B[Record plan and actions]
    B --> C[Send operations to control points]
    C --> D{Outcome per action known?}
    D -->|Unknown or transient error| E[Wait, retry, or reconcile]
    E --> C
    D -->|Yes| F[Verify against scope]
    F --> G{Sufficient evidence?}
    G -->|Sufficient| H[Completed within declared scope]
    G -->|Missing or privilege remains| I[Partially revoked or unverified]
    I --> J[Alert and assign remaining items]
    J --> E
```

States such as `REQUESTED`, `EXECUTING`, `VERIFYING`, `PARTIALLY_EFFECTIVE`, `COMPLETED`, or `ESCALATED` are system design choices, not universal standards. Define state transition conditions clearly and do not conflate `FAILED` with “privilege definitely remains active.” A timed-out operation may have been applied at the target; the outcome at that moment is unknown and requires re-querying.

### 6.1. When Only Part of the Actions Succeed

For example, checkout permission was blocked, yet the gateway could not close the session because the connector lost connectivity. Logs should show:

- Block checkout action: applied and verified.
- Remove membership action: applied, awaiting observation on the target system.
- Close session action: timed out, effectiveness unknown.
- Overall request: incomplete; handling owner and next check time identified.

Do not re-grant successfully revoked privileges just to restore everything to a uniform state. If restoring privileges is needed for business reasons, that is a new grant decision with corresponding approval, rationale, and logs.

### 6.2. Retries and Idempotency

Each request needs a stable `revocation_id`; each action has an `action_id`; each attempt has a new `attempt_id`. If the API supports idempotency keys, use a stable key for the same action per the API contract. Do not treat simply adding an idempotency field to a log as making the API idempotent.

Before retrying an operation with an uncertain outcome, read current state or query the provider operation where possible. If the membership is already gone, record `DESIRED_STATE_ALREADY_PRESENT` alongside the read-back evidence; do not fabricate a new successful deletion.

Retries require limits, appropriate backoff, and escalation conditions. Every failure remains in history. A subsequent successful retry does not erase evidence that the privilege once persisted past expiration.

### 6.3. Concurrent Changes and Re-Granting

While revoking `grant-731`, a new request may issue `grant-732` for the same person and resource. Do not run “delete all user privileges” if the scope covers only the old grant. Conversely, do not leave the old membership intact simply because a new grant is seen without reconciling specific sources and privileges.

Entitlements must be linked to their issuing source, grant version or generation, expiration, and dependency references. If the target system only has a single membership shared across multiple grants, the orchestrator needs clear privilege aggregation rules. Logs must indicate which valid grant keeps the membership present, rather than vaguely reporting revocation failure.

For privileges re-granted outside normal process, emit a new drift detection event. Do not overwrite the previous verification event: it reflected an observation at a point in time, not a guarantee that the privilege would never reappear.

## 7. Sessions, Tokens, and Credentials: Three Sources of Lingering Privileges

### 7.1. Open Sessions

Removing a role may only affect the next authentication or authorization check, depending on the target system's mechanism. An existing session may hold authorization state captured at login. Therefore, policy must define whether to terminate sessions, refresh privileges, or only block the next access attempt.

Session logs should link `session_id`, gateway, target resource, initiating identity, grant, and closure reason. Distinguish close requested, gateway closed, and target observation if available. A record stating “no longer on gateway” does not by itself prove no direct access path exists.

### 7.2. Issued Tokens

Disabling an account or client may not immediately cause all issued tokens to be rejected. Validity depends on token verification mechanisms, introspection, revocation lists, caches, TTLs, and acceptor behavior.

Logs must record the token type using a safe identifier, the scope to revoke, known expiration times, and relevant checkpoints. If you can only block new token issuance and wait for old tokens to expire, explicitly represent the remaining validity window; do not log the block-issuance timestamp as the time all old tokens ceased working.

### 7.3. Credentials and Service Accounts

Credential rotation is not synonymous with immediate invalidation of the old version. Some systems support two concurrent versions for consumer cutover; others allow only one secret at a time. Plans and logs must reflect the actual mechanism.

For service accounts, you must know which credential version was invalidated, which consumers migrated, that old checks fail, and that new checks succeed if service continuity is planned. Do not log secret values for reconciliation; use version IDs or secret store references.

If a consumer has not yet migrated and holds an approved exception for the old credential, record the owner, scope, and exception expiration. In suspected compromise incidents, the decision to retain an old credential must be made by the incident response process and authorized personnel, not guessed by a connector.

## 8. Ensuring Log Quality and Reliability

### 8.1. Time and Ordering

Use timestamps with explicit timezones; normalize to UTC for aggregation. Keep both source time and collection time if the two systems differ. Clock skew or late-arriving logs can cause receipt order to differ from occurrence order.

If the source provides a sequence number or operation version, store it to aid ordering. Do not infer causality solely from two close timestamps. `revocation_id`, `action_id`, and source event IDs link chains much more reliably.

For latency metrics, specify the exact timestamp pair and validity conditions. If the source clock is unreliable or end time precedes start time, flag a data quality issue rather than publishing negative latency or silently altering source timestamps.

### 8.2. Do Not Let the Revocation Path Destroy Its Own Evidence

A common design flaw is using the very credential about to be revoked to send the final logs. Once the credential is invalidated, confirmation logs can no longer be delivered. The audit channel should have its own identity and permissions, controlled independently from the subject being revoked.

In normal flows, use a durable journal or transactional outbox to record intent before performing side effects, then ship logs to the central store. Monitor backlog, unsent records, write failures, and reconciliation mechanisms; an outbox does not by itself guarantee logs reached the SIEM.

For emergency revocations, policy must define how to proceed with containment when the log destination is unavailable, such as a protected local journal forwarded later. Do not default to skipping containment simply because the SIEM is down, nor silently drop logs. The emergency handling path needs its own trail and operational alerts.

### 8.3. Protecting Integrity and Access Rights

The log store should restrict append, read, export, and admin privileges by role; a revoked person must not be able to delete evidence about themselves. Append-only storage, tamper-resistant storage, or equivalent controls must match the threat model and operational capability.

Checksums help detect modifications when a trustworthy baseline exists, but a checksum placed beside the file in the same location where an attacker can alter both does not prove provenance. If using signatures, hash chains, or timestamps from an independent service, protect keys, trust anchors, and corresponding verification procedures.

Late logs or corrected outcomes must be represented by supplemental events referencing the old record. Do not delete a failed event and replace it with a success. A projection can be updated for dashboards, but source event history must remain preserved for traceability.

### 8.4. Limiting Sensitive Data

Do not log passwords, private keys, bearer tokens, refresh tokens, session cookies, or full responses containing secrets. Also avoid logging raw connector diagnostic data if it is unknown whether it carries sensitive information.

Prefer normalized error codes, controlled evidence references, and non-credential identifiers. User-entered text must be serialized properly to prevent log injection. Read permissions and retention limits must follow organizational data classification, investigative, and audit policies; no single retention period fits all systems.

## 9. Reconciliation and Anomaly Detection

### 9.1. Reconciling from Grants to Actual Privileges

A reconciliation process can operate as follows:

1. Retrieve grants that expired, were canceled, or were required to terminate due to an incident.
2. Identify privileges, credentials, and sessions within each grant's revocation scope.
3. Locate revocation requests and per-action states by stable IDs.
4. Reconcile against observed states at control points, not merely PAM's projection.
5. Create remediation tasks for lingering privileges, unknown states, or missing evidence.

Grants with no revocation events must be included. Querying only the revocation table will miss cases where the scheduler never created a request at all.

### 9.2. Useful Alert Conditions

| Condition | What to Check | Initial Handling |
|---|---|---|
| Grant expired without a revocation request | Scheduler failure, lost event, or broken link | Check grant source, journal, and queues |
| API accepted command yet overdue without verification | Slow propagation, connector failure, or target failed to apply | Query operation and target state |
| Privileged access occurred after verification milestone | Alternate privilege path, lingering session, re-grant, or clock skew | Reconcile grant, session, resource, and timestamps |
| Single action fails repeatedly | Control point issue or insufficient connector permissions | Assign to corresponding owner and handle remaining items |
| Actual privilege exists without valid grant | Lingering privilege or out-of-band grant | Emit drift event and investigate grant source |
| Spike in revocations lacking actor/initiator | Dropped fields or integration change | Check schema and log emission pipeline |

“Access after revocation” must be analyzed before concluding a violation. An event may have been collected late, belong to a valid new grant, or reflect read activity outside the revoked privilege. Conversely, do not ignore it merely because the PAM dashboard shows green.

### 9.3. Operational Metrics

Metrics should have clear denominators and meanings:

- **Revocation request coverage:** number of due grants with a revocation request divided by total due grants in the monitoring window.
- **Verification coverage:** number of requests with sufficient evidence within scope divided by total requests requiring verification.
- **Verified effectiveness latency:** difference from request milestone to sufficient-evidence milestone; calculate only on cases with valid timing data, while reporting the count of unverified cases.
- **Overdue backlog:** number of open actions or requests exceeding handling targets, broken down by target system and risk level.
- **Post-verification lingering privileges:** count of findings where privileges reappeared or remained usable, categorized by root cause after reconciliation.

In the example above, the time from request to sufficient evidence was 8.2 seconds. This is an illustrative measurement for a single case, not a recommended SLA. Do not use the average latency of successful cases to mask long-hung requests that lack an end timestamp.

## 10. Practice Scenario: Session Close Failure After JIT Expiration

### 10.1. Facts

An engineer is granted server maintenance privileges via PAM until 10:30. Upon expiration, PAM blocks new checkouts and removes the administrative membership. The gateway sends a session termination command, which times out. At 10:32, the target system still records an administrative action from that account.

Do not immediately conclude the engineer overstepped privileges; nor conclude revocation succeeded simply because the membership was removed.

### 10.2. How to Read the Evidence

First, link events by grant, account, session, and resource. Check the source timestamp of the administrative action, not only when the SIEM ingested the log. Determine whether the action belonged to the old session and fell within the privileges slated for revocation.

Next, treat the gateway timeout as an uncertain outcome. Query session state at the gateway and, where appropriate, reconcile connections on the target. If the session remains active, append a new event stating revocation is only partially effective; dispatch session termination through an authorized procedure.

If no session remains on the gateway yet activity continues on the target, investigate direct access paths, other sessions, or new grants. Blocking new checkouts does not address credentials the user already knows. Whether credential rotation or account disabling is required depends on revocation scope and incident severity, with logs recorded for each decision.

### 10.3. Completion Criteria

A case is only marked complete when every obligation in scope has an appropriate outcome, or a scope change has been approved by an authorized person and explicitly recorded. Anything unobserved must remain visible as a limitation, not disappear from reports.

The evidence package must enable another person to reconstruct the chain: initial grant, expiration milestone, revocation request, attempts, read-back results, remediation actions, and scoped conclusion. Session recordings, if used, are referenced via a protected store rather than embedded in full inside orchestration logs.

## 11. Self-Check Exercises

### Exercise 1: API Returns Success

The connector returns `200 OK` for a role removal request, but the system does not read back target state. Which status should be recorded?

**Hint:** the API operation may be recorded as succeeded according to the API contract; effectiveness status must reflect unverified if suitable evidence is lacking. You must know whether that API confirms application or merely acceptance, and which check proves the business requirement.

### Exercise 2: Privilege Still Exists from Another Grant

A temporary grant was revoked, yet the same user holds another approved grant for a different task. A check observes the user still has the privilege. Did revocation necessarily fail?

**Hint:** check the scope. Revoking one grant can be complete while the user still holds privilege from another valid source. If the requirement is to remove all administrative capability for the user, the remaining privilege sources must be included in the action plan.

### Exercise 3: Missing Revocation Events

The dashboard shows zero failed revocation requests, yet many grants have expired. How do you verify?

**Hint:** take the set of due grants as the reconciliation baseline, and find grants missing requests or verification. Querying only failed events will not detect events that were never created.

### Exercise 4: Old Credential Still Works

The vault blocked checkout and created a new secret version, yet authentication with the old version still succeeds. What needs to be logged?

**Hint:** record checkout blocking and new version creation separately; record that the old credential has not been invalidated or remains in a policy-defined transition period. Identify the owner, deadline, relevant consumers, and risk; do not report the entire revocation as effective.

## 12. Key Design Takeaways

Privilege revocation logs are valuable when they link revocation intent to changes at each control point and evidence of effectiveness. Scope must be specific down to the relevant grant, privilege, resource, credential, or session; conclusions always remain tied to the scope and time of observation.

A sound design retains retry history, faithfully represents unknown states, and detects both missing requests and lingering privileges. Revocation permissions, log emission permissions, and evidence store administration permissions must be arranged so that disabling an account never destroys the investigative trail for that account.
