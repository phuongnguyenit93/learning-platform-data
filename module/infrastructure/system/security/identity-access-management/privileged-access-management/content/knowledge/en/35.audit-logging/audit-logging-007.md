# Policy Change Logging in PAM

## 1. Why Must Policy Changes Have a Dedicated Audit Trail?

In a Privileged Access Management (PAM) system, a single policy change can affect many accounts, resources, and administrative sessions simultaneously. Increasing JIT duration from 30 minutes to 8 hours, removing an approval requirement, or allowing credential export can all expand privileges without creating a new administrative account.

Login logs or session recordings do not fully answer the question: **why did the system permit this action at that moment?** To answer, you must know which policy version was active and who modified it.

For example, a database administrative session opens at 10:15:

- Session logs show the user and accessed resource.
- Privilege grant logs show the JIT request was approved.
- Policy change logs show at 10:05 the two-approver requirement was lowered to one person.
- Deployment logs show the new policy actually took effect on the gateway handling the session.

The four evidence types relate to each other without replacing one another. A line reading “policy updated successfully” only indicates an update operation occurred; it does not prove change scope, authority, approval process, or effective time.

This lesson focuses on **logging changes to privileged control policies**. Changes to audit logging configuration are also treated as a sensitive policy change category, because they govern what evidence the system can still see and retain.

After this lesson, learners will be able to design audit events for the policy change lifecycle, separate intent from actual outcome, link events to privileged sessions, and verify detection of control relaxation.

## 2. Identifying Objects to Monitor

A policy is not merely a configuration file. It may reside in a database, Git, a control service, or multiple rules distributed across PAM components. What matters is identifying the exact control objects and every path capable of modifying them.

| Policy Group | Example Change | Impact to Represent in Logs |
| --- | --- | --- |
| Privilege scope | Add admin group to a safe/vault or resource group | Which subjects gained privilege, which resources are affected |
| Approval | Remove independent approval step, add eligible approvers | Before/after control level and approver identities |
| JIT/JEA | Increase TTL, open additional allowed scripts or tasks | Privilege lifetime and new operation scope |
| Authentication | Drop strong authentication condition for privileged paths | Which condition was relaxed and exception scope |
| Credential | Enable viewing secrets, alter checkout or rotation mechanism | How credential usage changed, without logging secret values |
| Admin session | Disable session recording or reduce command logging scope | Scope of observability loss |
| Break-glass | Add emergency account, extend exception | Trigger conditions, duration, and post-use review procedure |
| Audit logging | Disable a log source, alter filter, destination, or retention | Extent of evidence reduction, old/new target, and application result |
| PAM administration | Change role permitted to edit policies or collector config | Who can alter controls and who could conceal changes |

Beyond direct create/modify/delete operations, monitor:

- Attaching or detaching policies from user groups, environments, or resource sets.
- Changing priority or rule ordering that alters privilege evaluation outcomes.
- Enabling, disabling, rolling back, bulk importing, and restoring configurations.
- Modifying parent policies or shared objects affecting multiple child policies.
- Changing referenced values such as identity groups, access schedules, or target lists.
- Editing configuration directly on a node causing runtime state to drift from the source of truth.

A policy whose content stays unchanged yet gets attached to the “all production servers” group is still a security-relevant change. Monitoring only policy file hashes would miss this application-scope change.

## 3. Distinguishing the States of a Change

Do not collapse the entire lifecycle into a single `SUCCESS` state. In distributed environments, a change may be saved successfully yet loaded by no gateway; or it may apply partially and then roll back.

An event model can include:

| Illustrative Event | What Happened | What Cannot Yet Be Concluded |
| --- | --- | --- |
| `policy.change.requested` | System received an identifiable, inspectable request | Request was allowed or configuration changed |
| `policy.change.denied` | Request was rejected at a control step | No other change path exists outside this flow |
| `policy.change.approved` | An authorized person or mechanism approved | Approved version is the one deployed |
| `policy.change.committed` | New version was saved to authoritative config store | All enforcement points run the new version |
| `policy.activation.succeeded` | An enforcement point confirmed activating the version | Entire deployment scope succeeded |
| `policy.activation.failed` | Activation at one enforcement point failed | Other points also failed |
| `policy.rollback.committed` | Config store received a restorative change | Restored config is active everywhere |
| `policy.drift.detected` | Observed state differs from expected state | Cause is definitely malicious attack |

Event names are lesson design conventions, not a specific product API. Systems may use different names while keeping clear meanings.

A change should be tracked across at least three timestamps:

1. Time the action occurred at the source.
2. Time the event was received by the collector.
3. Time the version took effect at the enforcement point.

Add `scheduled_effective_at` when a change is scheduled. Do not treat the scheduled time as proof of activation. When clocks across systems skew, also use config versions, per-object sequence numbers, and correlation IDs to reconstruct sequence rather than sorting by timestamp alone.

## 4. What Questions Must Audit Events Answer?

### 4.1. Who Executed It and on Whose Behalf?

Record the system-authenticated identity rather than pulling a username from an arbitrary request field.

Useful fields include:

- `actor.principal_id`: stable identifier of the human or workload invoking the operation.
- `actor.principal_type`: human, service account, or workload.
- `actor.auth_session_id`: link to the relevant authentication session.
- `actor.delegated_by`: originating identity when a verified delegation mechanism exists.
- `actor.authentication_context`: normalized reference or description of authentication context.
- `source.channel`: admin UI, API, pipeline, or emergency procedure.
- `source.workload_id`, `source.pipeline_run_id`: automation source if applicable.
- `source.address`: address observed at a trusted component.

Network addresses aid investigation without proving human identity. A service account shared across pipelines is also insufficient for accountability without a run ID and chain linking back to the initiator.

Do not log access tokens, session cookies, or private keys as “authentication proof.” Retain only reference identifiers unusable as credentials.

### 4.2. Which Object and Scope Were Modified?

Include stable identifier of the policy, policy type, environment, owning unit, and attachment scope. Display names can change; stable IDs track history across renames.

When logs come from multiple tenants, `tenant_id` is a partitioning and access-control boundary, not just a search tag. The same `policy_id` in two different tenants must never be treated as the same object.

For bulk changes, log a parent event describing the batch and child events per object with individual outcomes. “Bulk update completed” is insufficient when 3 out of 100 policies failed to update.

### 4.3. What Were the Before and After Contents?

A useful record typically contains:

- Previous version and new version.
- List of changed field paths.
- Before/after values of safe fields.
- Reference to a protected configuration snapshot.
- Before/after scope details if attachment scope changed.
- Impact summary computed using explainable rules.

Hashes help compare configurations without replacing snapshots or diffs. From a single hash alone, investigators cannot tell whether TTL increased or session recording was turned off.

If hashing structured objects for comparison, define canonicalization rules and version. Identical JSON with different key orderings can produce different bytes. A snapshot hash also does not prove every node loaded that snapshot.

### 4.4. Why and Under What Authority?

Record change request, ticket, reason, approver, approval time, and version or hash of the approved content.

A `ticket_id` string typed into a form does not by itself prove the ticket is valid. The system must verify ticket status and allowed scope if the process relies on tickets. Distinguish “user-declared reference” from “system-verified approval.”

Approvals must bind to exact content. If a user alters TTL after approval, the new version must be re-evaluated per procedure rather than implicitly carrying over the old version's approval.

### 4.5. What Was the Actual Outcome?

Record structured status and reason codes: denied for lack of permission, version conflict, storage error, deployment failure, or expired approval.

Error messages should be sufficient for investigation without dumping entire requests, stack traces containing secrets, or sensitive connection details into the audit stream.

Distinguish:

- `operation_result`: outcome of the recorded action.
- `activation_state`: application status at enforcement points.
- `delivery_state`: event delivery status to the log system.

Successfully shipping a log does not mean the policy change succeeded, and a successful policy change does not mean the log reached the central store.

## 5. Structured Event Example

Suppose an administrator increases the maximum JIT duration for the production database group from 30 minutes to 120 minutes. Below is an illustrative event at configuration commit time:

```json
{
  "schema_version": "pam-policy-audit/1",
  "event_id": "evt-0471",
  "event_type": "policy.change.committed",
  "occurred_at": "2026-01-15T03:05:12Z",
  "received_at": "2026-01-15T03:05:13Z",
  "tenant_id": "tenant-training",
  "correlation_id": "chg-0184",
  "request_id": "req-0823",
  "actor": {
    "principal_id": "user-024",
    "principal_type": "human",
    "auth_session_id": "auth-0502"
  },
  "source": {
    "channel": "admin_api",
    "address": "192.0.2.24"
  },
  "policy": {
    "id": "policy-db-jit",
    "kind": "jit_access",
    "environment": "production",
    "scope_id": "resource-group-db-prod",
    "previous_version": 17,
    "new_version": 18
  },
  "changes": [
    {
      "path": "/access/max_duration_minutes",
      "before": 30,
      "after": 120
    }
  ],
  "authorization": {
    "change_request_id": "CR-0184",
    "approval_id": "approval-052",
    "approval_verified": true,
    "approved_policy_version": 18,
    "approver_ids": ["user-061"]
  },
  "impact": {
    "direction": "privilege_expansion",
    "reasons": ["JIT_MAX_DURATION_INCREASED"]
  },
  "result": {
    "operation_result": "committed",
    "activation_state": "pending"
  }
}
```

This is an illustrative schema, not a requirement to copy verbatim into every system. An implementation must explicitly define data types, required fields, length limits, sensitive fields, and schema versioning rules.

The address in the example is for documentation only. In deployment, source addresses must be taken from trusted transport or proxies per actual architecture; never blindly trust client-supplied headers.

When a gateway successfully loads version 18, emit another event:

```json
{
  "schema_version": "pam-policy-audit/1",
  "event_id": "evt-0472",
  "event_type": "policy.activation.succeeded",
  "occurred_at": "2026-01-15T03:05:19Z",
  "tenant_id": "tenant-training",
  "correlation_id": "chg-0184",
  "causation_event_id": "evt-0471",
  "policy_id": "policy-db-jit",
  "policy_version": 18,
  "enforcement_point_id": "gateway-db-01",
  "operation_result": "activated"
}
```

If there are three gateways, an event from `gateway-db-01` only proves that gateway's outcome. A deployment orchestrator can aggregate scope-wide state from individual confirmations, provided it knows the expected enforcement points and timeout thresholds.

## 6. Capturing All Change Paths

A common design mistake is logging only in the admin UI. Users can still modify policies via APIs or pipelines without appearing in the audit trail.

Place event emission at the authoritative change-execution layer through which all valid call paths pass. Then supplement with evidence from other components for cross-checking.

| Change Path | Evidence to Link |
| --- | --- |
| Admin UI | Auth session, request ID, control decision, policy version |
| API | API-calling identity, used permission, request ID, change result |
| Pipeline | Commit, run ID, workload identity, config artifact, approval |
| Break-glass | Triggering person, reason, duration, scope, and post-event review |
| Backup restore | Person or workload restoring, source version, restore scope |
| Direct edit on node | OS/platform evidence and drift detection event |

A Git commit shows source content changed. It does not prove the config was deployed, nor does it identify the version currently running on the gateway.

If a pipeline uses a workload identity to deploy, the change event must record that exact workload as the direct actor. The person who opened the pull request or clicked run is a related identity in the provenance chain and should not be misattributed as directly calling the API.

Direct database or filesystem edits can bypass normal event-emission layers. Restrict such paths via access controls, platform monitoring, and comparing actual state against the authoritative source. Drift detection is a compensating check and cannot guarantee recovering the actor's identity if direct edit paths lack logs.

## 7. Avoiding the “Policy Changed Without a Log” State

### 7.1. The Gap Between Two Write Operations

The following design creates a gap:

```text
1. Save new policy version.
2. Send audit event over the network.
3. Return result.
```

If the process stops between step 1 and step 2, the policy changed yet no event was sent. If the log is sent first before saving the policy, an event may exist even though the save failed.

Therefore, define precisely what qualifies as “audit recorded.” It might mean written to a durable local queue, committed as an outbox record, or acknowledged by the central store. These three conditions differ.

### 7.2. Transactional Outbox Within the Same Transaction Boundary

When policy config and the outbox reside in the same transaction-capable system, save the new version and commit event in the same transaction:

```text
begin transaction

  current = load_policy_for_update(policy_id)
  assert current.version == expected_version

  verify_authorization(actor, requested_change)
  verify_approval_matches(requested_change)

  next = build_next_version(current, requested_change)
  event = build_sanitized_audit_event(current, next, actor)

  save_policy(next)
  insert_outbox(event_id, event)

commit transaction

dispatcher:
  read_unpublished_outbox()
  send_to_audit_sink()
  mark_delivery_after_acknowledgement()
```

This is pseudocode illustrating transaction boundaries, not a full implementation. It guarantees the config change and outbox record commit or roll back together **within the stated transaction boundary**. It does not yet guarantee the event reached the central store or that the policy took effect on all nodes.

Denied requests do not modify the policy and have no commit record in this transaction. Denied requests still must be logged via an appropriate audit flow; avoid creating a denial event inside a transaction that subsequently rolls back and erases the evidence.

### 7.3. Retries and Duplicates Are Expected States

The dispatcher may send successfully without receiving an acknowledgment, and then resend. Therefore:

- Assign a stable `event_id` for the same event.
- Allow consumers to handle duplicates by event identifier.
- Never deduplicate solely by comparing actor, timestamp, and policy.
- Monitor undelivered record count, oldest record age, and sink errors.
- Protect dead-letter queues; an event must not be considered handled merely because it moved to this queue.
- Maintain per-policy version ordering when needed; do not assume a single global ordering across all objects.

Two user submissions of identical content can still be two distinct attempts requiring two request IDs. If the API supports idempotency, define how a request executes once and how retries link together.

### 7.4. Policy When the Audit Pipeline Fails

For relaxing privileged controls, a design may disallow commits if durable evidence cannot be written. Conditions must be clear: failing to write to the outbox differs from the central store temporarily not receiving logs.

Do not assume every log delivery error must halt all PAM operations. Design according to risk level and availability requirements:

- Are changes allowed when durably persisted locally yet not shipped externally?
- How long and how large may the queue grow?
- When reserve capacity nears exhaustion, which change types are blocked?
- Which independent evidence channel does break-glass use?
- Who is permitted to enable exceptions and how do exceptions auto-expire?

Exceptions must not become an uncontrolled “skip audit” button. If an emergency mechanism exists, invoking it must itself generate evidence and alerts outside the failing component.

## 8. Logging Useful Diffs Without Exposing Secrets

Do not dump entire requests or full configurations into audit logs. PAM configuration can contain sensitive details even when designers view it merely as policy.

A safer approach classifies fields:

| Data Type | Illustrative Logging Method |
| --- | --- |
| TTL, approver count, session recording toggle | Structured before/after values |
| Group IDs, roles, resources | Stable IDs with log read access controls |
| Secret references | Reference ID or version if appropriate, never log secret values |
| Passwords, tokens, private keys | Do not collect into audit events |
| User-entered change reason | Length-limited, control characters sanitized, prevent record corruption |
| Full configuration snapshot | Stored in separate protected store; log holds reference and comparison info |

Maintain an allowlist of loggable fields per policy type. Relying solely on a blacklist of names like `password` often misses secrets located in URLs, headers, or differently named fields.

Replacing a secret value with its hash also does not make it safe by default. Secrets from small domains can be guessed; hashing must not become a workaround for rules banning credential logging.

When a secret changes, logs can state “credential reference changed from version A to B” or “credential rotated,” depending on the model. Knowing the credential value is unnecessary to prove credential-controlling policy changed.

For free-form data, use structured serializers instead of concatenating strings into a single log line. Newline characters in a change reason must never forge an extra event on an analysis screen. Also protect the rendering layer so data is not interpreted as active code or markup.

## 9. Protecting Evidence from Privileged Actors Themselves

PAM manages highly privileged users, so you cannot assume monitored actors lack the ability to affect collectors or log stores.

Control design should separate:

- Permission to edit policies.
- Permission to configure audit collectors and filters.
- Permission to read evidence.
- Permission to alter retention periods.
- Permission to delete or manage storage protection mechanisms.

Prevent a single administrator from relaxing a policy, disabling logging, erasing traces, and self-confirming the change as valid.

Supporting measures include shipping logs to an independent administrative domain, restricting modify/delete rights, using tamper-resistant storage per requirements, and retaining integrity verification evidence. Immutable storage configurations still require verifying scope and administrative permissions; feature names do not replace verification.

Hash chains can help detect alterations or missing links when trust anchors and verification materials are protected. If the same actor controls all history and anchors, they can rebuild the chain. Therefore, do not equate “has hashes” with unforgeable.

Searching, exporting, and managing audit logs must also be appropriately monitored. Evidence can reveal identities, resource topology, and sensitive operational details; log viewing rights should not be granted automatically to everyone with PAM admin privileges.

## 10. Logging Policy Changes Require Special Monitoring

A dangerous event is “disable policy change logging.” If only the disabled system logs this event, the exact trail needed to detect the action can be lost.

Monitor these changes specifically:

- Disabling or reducing event sources.
- Adding filters dropping actors, resources, or action types.
- Redirecting log destinations outside managed scope.
- Reducing retention or expanding log deletion rights.
- Reducing logging granularity, losing before/after details or source identity.
- Disabling integrity checks, heartbeats, or missing-source alerts.
- Changing collector credential permissions.

An independent control path can record configuration requests before changes activate, alongside subsequent check results. Combine heartbeats, source sequence numbers, config version reconciliation, and test events to verify the audit channel remains functional.

Absence of logs over a period does not by itself prove auditing was disabled: the system may have had no activity, the network may have failed, or the collector may be lagging. Alerts should rely on contextual signals—for example, a source that normally sends heartbeats exceeding its latency threshold right after a filter config change.

New log destinations must be governed as data-flow changes. Changing an endpoint can both cause evidence loss in the old store and leak data to unauthorized locations.

## 11. Linking Policies to Privileged Sessions and Grant Decisions

When investigating yesterday's access session, the current policy does not necessarily match the policy active when the session opened.

Each grant decision or session initiation should retain references to:

- Policy and version used for evaluation.
- Enforcement point that made the decision.
- Related access request or entitlement.
- User identity and target resource.
- Evaluation timestamp and duration of the granted privilege.

If the system re-evaluates policy while a session is running, emit separate re-evaluation or revocation events. Do not assume policy changes automatically update all existing sessions.

Likewise, increasing max TTL in a policy may affect only new requests. Revoking a policy may or may not terminate already-open sessions depending on enforcement mechanics. Logs must reflect actual behavior rather than leaving investigators guessing from policy names.

Timeline example:

```text
03:05:12  Policy v18 committed; max JIT TTL: 30 -> 120 minutes
03:05:19  gateway-db-01 confirmed v18 activation
03:06:02  JIT request req-access-77 evaluated under v18
03:06:05  Session pam-session-88 opened on gateway-db-01
03:20:00  Policy v19 restored max JIT TTL to 30 minutes
03:20:08  gateway-db-01 confirmed v19 activation
03:20:10  System separately reviewed grants and sessions issued under v18
```

The last line is an activity that must be executed and logged per design; never infer it happened solely because v19 activated.

## 12. Detecting Risky Changes and Configuration Drift

### 12.1. Detecting by Change Semantics

Detection rules should inspect structured before/after fields rather than merely searching message text for keywords.

Examples of notable conditions:

| Condition | Why Notable | Context to Add |
| --- | --- | --- |
| Approver count decreased | Reduces independent control | Exception policy and production scope |
| TTL raised above internal threshold | Extends privilege usage window | Approved duration, ticket, target scope |
| Secret view or export enabled | Increases secret usage outside managed channels | Actor, resource, and expiration time |
| Session recording disabled or auditing reduced | Reduces observation evidence | Independent collection path, heartbeat, related changes |
| Overly broad group added | Expands number of privilege holders | Group members, policy binding, and environment |
| Edited and quickly rolled back | May create a brief privilege window | Privileged activity during that window |
| Policy changed outside standard pipeline | Potential process bypass | Verified break-glass or configuration drift |

These are signals needing evaluation, not conclusive proof of attack. A valid emergency change may still warrant alerts and review.

### 12.2. Example Detection Logic

```text
when event.type == "policy.change.committed"
 and event.policy.environment == "production"
 and any change where
       path == "/session/recording_enabled"
       and before == true
       and after == false:

    create_alert(
        policy_id,
        previous_version,
        new_version,
        actor,
        correlation_id,
        approval_reference
    )
```

This illustrative logic checks only one simple field. In practice, policies can involve inheritance, exceptions, and combined conditions. A rule that appears to tighten a child policy can still open privileges if parent policy or rule precedence changes simultaneously.

Missing data must also be handled: a “committed” event lacking actor, version, or required diffs is an audit quality error requiring attention, not something to silently skip because a rule failed to match.

### 12.3. Detecting Drift

Periodically compare versions or configurations observed at enforcement points against expected state. Distinguish:

- Deployment latency within allowed limits.
- Failed deployments or missed nodes.
- Out-of-band modifications.
- Collection errors or normalization discrepancies.

Drift events should record expected state, observed state, observation source, and check timestamp. Do not assign an actor without evidence; use “unknown” state and correlate with platform logs to investigate.

## 13. Practice Scenario: Disabling Session Recording and Restoring It

An operations team detects a performance incident on a gateway. An administrator uses an emergency account to disable session recording for 20 minutes, then re-enables it.

Looking only at final state, the policy still reads “session recording enabled.” The temporary change vanished from current view yet may have impacted many sessions.

### 13.1. Evidence to Reconstruct

1. Real identity associated with emergency account usage and how it authenticated.
2. Change request, justification, scope, exception duration, and authorizing authority.
3. Before/after policy, version, and diff of the disablement.
4. Exact timestamp each gateway actually disabled session recording.
5. Sessions newly opened or existing during the affected window.
6. Re-enablement outcome on each gateway, not just control plane status.
7. Independent signals showing collectors and audit systems stayed operational.
8. Post-event reviewer and remediation actions for missing evidence.

### 13.2. Evidence-Based Handling

First determine the impact window at each enforcement point. If gateway A disabled recording at 09:00 while gateway B disabled it at 09:04, do not apply an arbitrary single timestamp to all sessions.

Next link privilege grant logs, session start/stop logs, target application logs, and remaining platform evidence. Those sources help reconstruct activity but cannot recreate session recordings that were never captured.

Re-enabling recording does not recover data unrecorded during those 20 minutes. Reports must explicitly disclose gaps and the confidence bounds of conclusions.

Finally, verify whether exception auto-expiration or restoration actually applied. Stopping at “ticket closed” does not prove enforcement points returned to required state.

### 13.3. Improving the Design

A better design can replace broad disablement with a narrow-scoped exception having an explicit expiration and monitored restoration. Where operationally feasible, maintain other evidence types while session recording is reduced.

Every exception still requires creation, activation, expiration, restoration, and review events. Automated mechanisms can also fail, so monitor actual outcomes rather than just configuring timers.

## 14. Technical Testing for Policy Change Audit Pipelines

Testing aims to prove events are accurate, complete, linkable, and free of data leaks—not merely checking that “a log line exists.”

| Scenario | Expected Outcome |
| --- | --- |
| Valid policy edit via UI | Actor, request, diff, version, approval, and outcome are linked |
| Same operation via API/pipeline | Change path remains traceable; workload and origin properly identified |
| Unauthorized request | Appropriate denial event exists; policy unchanged |
| Submitting old version after policy changed | Conflict detected; no wrong before/after recorded from another version |
| Modifying content after approval | Approval is not reused for modified content |
| Commit succeeds, one gateway fails | Log shows partial application with the failed enforcement point |
| Process stops after outbox commit | Event remains durable and can be forwarded |
| Dispatcher resends | Consumer does not count it as two actual changes |
| Central log store unavailable | Buffering/alerting/limits behave per designed policy |
| Outbox or buffer cannot write | Change handled per defined audit-failure policy |
| Request has secret in nested field | Secret does not appear in events, errors, or secondary queues |
| Reason contains newlines and special chars | Cannot inject fake events; log structure remains intact |
| Filter disabled or log destination changed | Evidence and alerts generated via appropriate control path |
| Quick change followed by rollback | Both changes preserved and linked; impact window not lost |
| Direct edit on node | Reconciliation mechanism detects drift under test conditions |
| Searching old session after many policy edits | Version used at grant decision time remains retrievable |

For recovery tests, verify both policy state and audit evidence. A system that restores configuration accurately while losing change history still fails investigative goals.

Define operational metrics for the audit stream: schema error rate, ingestion latency, backlog, silent sources, events missing required fields, and reconciliation success rate between expected and running versions. Concrete thresholds depend on operational requirements—do not copy a fixed number across all systems.

## 15. Common Misconceptions

**“We have Git history so we don't need policy change logs.”** Git history describes configuration source, whereas an audit trail must connect the executing person or workload, control decision, and actual deployment outcome.

**“Having an approver field in the payload is enough.”** A sender-declared identity differs from a system-verified approval bound to the exact version.

**“A success log proves every gateway updated.”** Control plane success must remain separate from activation confirmation at each enforcement point.

**“Logging more data makes investigation easier.”** Dumping full configs can expose secrets and make evidence unwieldy. Retain structured diffs, snapshot references, and correlation IDs.

**“Rollback means the change never happened.”** Grants or sessions may have been issued in the pre-rollback window. A rollback is a new change requiring separate logging and impact assessment.

**“If an audit log exists, it cannot be altered.”** Storage protections, privilege separation, verification, and monitoring are required. The mere existence of a log file does not guarantee integrity.

**“No logs means no changes.”** You must rule out silent sources, filter configurations, backlogs, and out-of-band change paths.

## 16. Self-Check Exercises

### Exercise 1 — Fix a Record Lacking Evidence

You receive the event:

```json
{
  "message": "admin changed production policy",
  "status": "success"
}
```

Identify the questions unanswerable from this record, then redesign it into a structured event. At minimum, identify stable actor, policy and scope, retrievable before/after or versions, timestamps, outcome, and link to change authority.

Do not add passwords, tokens, or full HTTP headers to the event.

### Exercise 2 — Analyzing Partial Activation

Policy v22 was committed. Two gateways run v22; one gateway still runs v21. A session opened during rollout.

Describe the evidence needed to determine which policy governed that session. Answers must rely on the enforcement point and decision version, not solely on v22's commit timestamp.

### Exercise 3 — Investigating a Short-Lived Change

A service account removed an approval requirement at 14:00 and restored it at 14:03. The ticket reads “integration testing.”

Outline a plan to verify change validity, pipeline origin, grants and sessions created in that window, and restoration status. Having a ticket is a reference to verify, not a conclusion that the change was valid.

Once design is complete, test answering from evidence: **who changed which control, under what authority, from which state to which state, where did it take effect, and which privileged activities were impacted?**
