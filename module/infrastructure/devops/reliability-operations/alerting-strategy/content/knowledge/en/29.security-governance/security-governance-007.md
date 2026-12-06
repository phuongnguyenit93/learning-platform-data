# Recording Change History and Alert Acknowledgement Actions

When an alert fails to reach the right team, is mistakenly disabled, or is closed before the service recovers, the first questions are usually: who changed the configuration, who acknowledged the alert, when did it happen, and what was the prior state? If the system only keeps current state, operations teams struggle to reconstruct events and distinguish technical failures from administrative actions.

This lesson belongs to the **Security and Governance** chapter of `DEVOPS_ALERTING_STRATEGY` — designing actionable operational alerts grounded in service health signals, SLOs, and user impact. The focus is on recording alert configuration change history and acknowledgement (ACK) actions, ensuring every action carries an identity, timestamp, reason, and linked trail, while distinguishing ACK from silence, resolve, and incident closure.

After this lesson, you will be able to:

- Identify which changes and operations must be written to the audit trail.
- Design event records containing actor, target, timestamp, before/after state, and correlation ID.
- Combine Git history, deployment logs, platform audit logs, and incident timelines.
- Distinguish acknowledge, assign, silence, resolve, and close.
- Apply RBAC, approvals, tamper-resistant storage, and sensitive data controls.
- Test end-to-end traceability from config change to notifications and responder actions.

## 1. Distinguishing Configuration History, Alert History, and Incident History

These three histories answer different questions and must be linked together:

| History type | Contents | Questions answered |
|---|---|---|
| Configuration audit | Changes to alert rules, labels, thresholds, notification policies, contact points, permissions, and silences | Who changed which config, what changed before/after, via which channel, and why? |
| Alert state history | Transitions between Normal, Pending, Firing, Recovering, or Resolved | When did the signal start and end? |
| Incident/action history | ACK, assign, comments, escalations, related silences, resolve, and close | Who took ownership, what did they do, what decisions were made, and who closed the incident? |

For example, a responder acknowledges an alert at 10:05, an engineer changes the threshold at 10:12, and the alert resolves at 10:20. Looking only at state history shows the alert cleared, without showing who handled it or whether the threshold changed mid-incident. Looking only at Git shows a config commit without showing responder acknowledgement. Connect all three sources using alert fingerprints, incident IDs, change IDs, or correlation IDs.

Change and action history is part of operational control. It supports incident investigation, change-impact analysis, compliance evidence, and anomaly detection. An audit trail is only valuable when data is trustworthy, searchable, and protected from arbitrary modification or deletion.

## 2. Identifying Which Events Must Be Recorded

Catalog events by risk and impact. At minimum, consider:

| Category | Events to record | Example investigation scenario |
|---|---|---|
| Alert rule | Create, update, delete, enable/disable, query edits, threshold, `for`, No Data behavior | Alert did not fire after failure condition occurred |
| Routing | Notification policy changes, matchers, route ordering, default contact point | Pages routed to an unstaffed channel |
| Contact point | Create, update, delete integration, receiver changes, credential reference edits | Notifications did not reach the team or went to the wrong people |
| Suppression | Create/edit/delete silences, mute timings, inhibition rules | Alerts were hidden while an incident occurred |
| Access control | Role edits, folder/datasource permissions, service accounts, or tokens | Unauthorized person altered production routing |
| Deployment | Pull requests, approvals, commits, plan/apply, rollouts, rollbacks | Live config differs from reviewed config |
| Alert action | Acknowledge, unacknowledge if supported, assign, reassign, comment, escalate, resolve, close | Unclear who took ownership or who closed the incident |
| Governance | Retention edits, audit export changes, log sinks, data protection policies | Audit trail was shortened or became inaccessible |

Not every dashboard read needs to generate an audit event. Focus on actions that alter alerting behavior, permissions, notification delivery, or incident state. If internal regulations require logging access to sensitive data as well, place those in a separate category with restricted log read permissions.

## 3. Designing a Complete Audit Event

A record must carry enough detail to answer **who did what, to which object, when, where, why, and with what result**.

Common fields:

| Field | Meaning | Example |
|---|---|---|
| `event_id` | Unique event identifier | UUID |
| `occurred_at` | UTC timestamp when the action happened | `2026-12-01T10:05:22Z` |
| `recorded_at` | UTC timestamp when the audit sink received and persisted it | `2026-12-01T10:05:23Z` |
| `actor` | Human or workload performing the action | user ID, service account |
| `actor_type` | Identity category | `human`, `service_account`, `automation` |
| `action` | Normalized action name | `alert.acknowledge`, `policy.update` |
| `target` | Affected object | alert fingerprint, rule UID, contact point UID |
| `environment` | Deployment scope | `production`, `staging` |
| `result` | Outcome | `success`, `denied`, `failed` |
| `reason` | Justification or ticket/change reference | `INC-4821`, short note |
| `before` / `after` | Prior and new values or redacted diff | threshold 1% -> 2% |
| `source` | Execution channel | UI, API, Terraform, GitOps |
| `request_id` / `correlation_id` | Link to request, change, or incident | `CHG-2026-1042` |
| `client_context` | Controlled technical context | IP, user agent, or workload identity where permitted |

Not every event has `before` and `after` config diffs. An acknowledge action may not change configuration; in that case, record before/after ACK state, actor, alert fingerprint, and incident ID. For denied actions, still log `result=denied` along with the target and policy reason if provided by the platform.

Example threshold change event:

```json
{
  "event_id": "7b3f3d8e-5b8d-4a44-ae65-4d4b0d31d10f",
  "occurred_at": "2026-12-01T10:12:00Z",
  "recorded_at": "2026-12-01T10:12:01Z",
  "actor": "user:ops-184",
  "actor_type": "human",
  "action": "alert_rule.update",
  "target": {
    "type": "alert_rule",
    "uid": "checkout-error-rate",
    "name": "CheckoutErrorRateHigh"
  },
  "environment": "production",
  "result": "success",
  "reason": "CHG-2026-1042: adjusted per approved SLO",
  "before": {"threshold": 0.01},
  "after": {"threshold": 0.015},
  "source": "grafana-ui",
  "correlation_id": "CHG-2026-1042"
}
```

Values in this example are synthetic. `occurred_at` and `recorded_at` are separated to detect delayed logs or clock drift on source systems. Synchronize clocks with NTP and store UTC timestamps to compare events across systems.

## 4. Recording Clear Acknowledge Actions

**Acknowledge (ACK)** means a person or team confirms receipt of an alert/incident and takes responsibility for the next step. ACK does not prove the fault is fixed, does not automatically mark the alert resolved, and does not necessarily stop notifications.

An ACK action should record at minimum:

- Alert fingerprint or incident ID acknowledged by the responder.
- Actor and the actor's role at the time of action.
- UTC timestamp of the ACK.
- Assigned person/team, if the action includes assignment.
- Reason or short note, optionally with change/incident reference.
- Prior and new state, e.g., `unacknowledged` -> `acknowledged`.
- Action source and outcome, including when denied.

Example ACK event:

```json
{
  "event_id": "c84af41e-f7d0-4d9c-b8de-85caa44c44f1",
  "occurred_at": "2026-12-01T10:05:22Z",
  "actor": "user:oncall-27",
  "actor_type": "human",
  "action": "alert.acknowledge",
  "target": {
    "alert_fingerprint": "f4a9c2...",
    "incident_id": "INC-4821"
  },
  "environment": "production",
  "result": "success",
  "before": {"acknowledged": false},
  "after": {"acknowledged": true, "assignee": "team:payments"},
  "reason": "Acknowledged, investigating payment dependency"
}
```

If a platform has no native ACK concept, never simulate ACK by arbitrarily mutating labels or creating silences. Use the acknowledgement feature of your chosen incident/on-call system, or a workflow with explicit state and audit events. In standard Prometheus Alertmanager, a silence temporarily mutes notifications by matcher and time; it is not an ACK and does not record responder ownership in place of an incident system.

## 5. Distinguishing ACK, Silence, Resolve, and Close

These actions have distinct meanings and conditions:

| Action | Meaning | Proves fault is gone? | What must be recorded |
|---|---|---|---|
| Acknowledge | Someone took ownership | No | Actor, timestamp, assignee, reason |
| Assign / reassign | Transfers handling responsibility | No | Old and new person/team, actor, reason |
| Silence | Temporarily stops notifications for matching alerts in a window | No | Matchers, creator, reason, start/end |
| Mute timing | Suppresses notifications on a configured schedule | No | Policy and schedule changes, approver |
| Resolve alert | Alert condition is no longer firing per rule | Signal evidence exists, yet semantics need confirmation | Alert state transition and timestamp |
| Close incident | Closes response record in incident platform | Only when verification workflow is complete | Actor, resolution code, summary, linked alerts |

Someone may ACK at 10:05, create a maintenance silence at 10:10, and resolve the incident at 10:40. These three actions must be three separate events linked to the same incident. Never overwrite ACK history when an incident resolves; preserve who acknowledged it before closure.

Silences require narrow scope and expiration. When a silence expires, notifications can resume if the alert is still firing. Resolution must reflect recovery conditions or approved handling procedures. Closing an incident should record a resolution summary and link recovery evidence; never treat ACK alone as sufficient reason to close.

## 6. Combining Git History, Deployment Logs, and Platform Audit Logs

No single history source captures every action. Combine sources:

| Source | Best evidence | Limitations |
|---|---|---|
| Git / pull requests | Who proposed, who reviewed/approved, config diff, and commits | Does not prove config deployed cleanly or show direct UI edits |
| CI/CD / Terraform state logs | Plan, apply, pipeline identity, artifacts, and deployment result | May miss UI/API edits outside the pipeline |
| Grafana audit log / activity log | Platform actions, actor, and target where supported | Coverage, retention, and fields depend on product/edition/workspace |
| Alert state history | Alert states and transition timestamps | Not a record of who edited rules or acknowledged incidents |
| Incident/on-call timeline | ACK, assign, comments, escalations, resolve, and close | Complete only if all actions go through that system |
| SIEM / centralized logs | Aggregation, correlation, and anomaly alerting | Depends on source quality and collection pipelines |

Git history does not replace runtime audit logs. If an admin edits a contact point directly in the UI, the latest commit will not reflect that edit. Conversely, a UI audit log shows who changed something without capturing the pull request review and approved rationale. Use change IDs or deployment IDs to join these sources.

In Grafana/Grafana Cloud, audit logging, activity history, and retention vary by product, version, and plan. Verify the actual capabilities of your workspace before relying on them for compliance requirements. Where platform audit logs do not cover an action type, collect events from APIs, provisioning pipelines, or identity providers per organizational policy; never assume every change is logged automatically.

## 7. Protecting the Audit Trail from Tampering and Data Loss

Audit logs are valuable when the actor performing an action cannot arbitrarily erase their own tracks. A typical architecture includes:

1. Event sources: Grafana, identity providers, Git, CI/CD, and incident platforms.
2. Collectors or log forwarders transmitting events over authenticated channels.
3. Centralized storage whose admin permissions are separated from alerting operators.
4. Retention and archival policies aligned with internal/regulatory requirements.
5. Mechanisms to detect dropped logs, retention edits, or stopped exports.
6. Role-based search and reporting tools.

Key controls:

- Use write-only/append-only accounts for audit pipelines where supported.
- Separate alert-editing permissions from audit log deletion or modification permissions.
- Use immutable/WORM storage or object locks when high tamper resistance is required.
- Encrypt in transit and at rest; restrict who can read sensitive contents.
- Synchronize clocks and store both `occurred_at` and `recorded_at`.
- Monitor log drops, collector backlogs, export failures, and storage capacity.
- Test archive retrieval and restoration periodically.

Hash chains or digital signatures can help detect unauthorized edits, but only if signing keys are independently protected and verification actually runs. Never treat an `immutable=true` config flag as proof of tamper resistance if an admin with the same privileges can delete the storage bucket.

### Example Append-Only Event Storage Model

An audit store can persist events as immutable JSON with ID and timestamp. With a relational database, a minimal table can look like:

```sql
CREATE TABLE audit_events (
  event_id UUID PRIMARY KEY,
  occurred_at TIMESTAMPTZ NOT NULL,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  actor TEXT NOT NULL,
  actor_type TEXT NOT NULL,
  action TEXT NOT NULL,
  target_type TEXT NOT NULL,
  target_id TEXT NOT NULL,
  environment TEXT,
  result TEXT NOT NULL,
  reason TEXT,
  before_state JSONB,
  after_state JSONB,
  source TEXT NOT NULL,
  correlation_id TEXT
);

CREATE INDEX audit_events_time_idx
  ON audit_events (occurred_at DESC);

CREATE INDEX audit_events_target_idx
  ON audit_events (target_type, target_id, occurred_at DESC);
```

This is an illustrative data model and does not create append-only guarantees by itself. Enforce database permissions so the application account has only `INSERT` and `SELECT` as needed, never `UPDATE` or `DELETE`; storage administrators must be separate from alert administrators. For strict audit requirements, export to an independent immutable store.

## 8. Limiting Sensitive Data in Audit Records

Audit trails need sufficient detail without becoming a sprawling store of secrets or personal data.

- Never log passwords, API tokens, webhook secrets, private keys, or decrypted secret values.
- For contact point changes, log the secret reference name or safe fingerprint/metadata, never URLs with embedded tokens.
- Strip `Authorization` headers, cookies, request payloads, and user data from logs.
- Store IPs, user agents, or identifiers only with valid purpose and proper retention policies.
- When storing config before/after states, redact sensitive fields and keep sanitized diffs.
- Restrict access to audit logs; searching logs can also expose operational details.
- Define retention according to data classification, audit requirements, and applicable law.

If a change touches a secret, the audit event should still record that the secret reference was rotated or updated, by whom, and the secret's version/safe fingerprint. Never store old or new secret values "for complete evidence."

## 9. Action Permissions and Approval Workflows

RBAC should separate viewers, ACK responders, configuration editors, and audit administrators. A reference matrix:

| Role | View alerts/history | ACK/assign/comment | Edit rules/policies | Administer retention/audits |
|---|---:|---:|---:|---:|
| On-call responder | Yes | Yes within assigned scope | Not by default | No |
| Service owner | Yes | Yes | Yes via review workflow | No |
| Alerting/platform admin | Yes | Yes when assigned | Yes, with controls | Not by default |
| Security/audit reviewer | Yes per scope | Not by default | No | Read and inspect audits |
| Audit storage admin | Per duty | No | No | Administer storage, cannot alter recorded events |

Apply least privilege: scope permissions by team/folder/environment, constrain service accounts, and review periodically. High-risk operations such as deleting a production contact point, editing root notification policies, disabling audit exports, or modifying admin roles should require a second approval or change ticket per organizational process.

Automation accounts must also have dedicated identities. Never share one token across multiple pipelines or users. Record `actor_type=automation`, service account, pipeline run ID, and commit SHA to distinguish automated actions from human actions.

## 10. End-to-End Traceability Walkthrough

Suppose the checkout error rate spikes and an alert fires at 10:00. An on-call engineer acknowledges at 10:05; after investigation, the Payments team updates the notification threshold via an approved change at 10:12; the metric recovers at 10:20 and the incident closes at 10:25.

A timeline can be reconstructed as follows:

| UTC time | Event | Evidence source |
|---|---|---|
| 10:00 | `CheckoutErrorRateHigh` transitions to Firing | Alert state history |
| 10:00 | Notification sent to `payments-oncall` | Notification log / contact point |
| 10:05 | On-call ACKs `INC-4821`, assigned to Payments team | Incident action history |
| 10:12 | Threshold raised from 1% to 1.5% under `CHG-2026-1042` | Grafana audit log + PR + deployment log |
| 10:20 | Alert transitions to Resolved after SLI stabilizes | Alert state history |
| 10:20 | Resolved notification sent | Notification log / integration receiver |
| 10:25 | Incident `INC-4821` closed with resolution summary | Incident timeline |

During an investigation, do not just read the timeline chronologically. Verify relationships across events: did the threshold edit carry a valid change ID and approval; was the ACK actor on the on-call schedule; did the resolved notification use the same incident key; did incident closure record a resolution code and recovery evidence?

## 11. Useful Audit Queries and Reports

Periodic reports help surface risks:

- Changes to production root policies or contact points over a chosen period.
- Actions disabling alert rules or creating long-lived silences.
- ACKs with no assignment, comment, or progress within SLA.
- Incidents manually closed while alerts are still firing.
- Changes to admin permissions, service accounts, or audit retention.
- Direct UI/API edits lacking a linked change ID or commit.
- Audit pipelines receiving no events during an expected window.

Example SQL finding production policy changes in the last 24 hours:

```sql
SELECT
  occurred_at,
  actor,
  action,
  target_id,
  reason,
  result,
  correlation_id
FROM audit_events
WHERE environment = 'production'
  AND action IN (
    'notification_policy.create',
    'notification_policy.update',
    'notification_policy.delete'
  )
  AND occurred_at >= now() - interval '24 hours'
ORDER BY occurred_at DESC;
```

This example assumes events are normalized to the schema shown earlier. In practice, action names and fields must match your system's taxonomy. Reports must have an owner who triages anomalies rather than building dashboards with no response workflow.

## 12. Testing the Audit Trail and ACK Operations

Test successful events, denied attempts, and logging failures:

1. **Config change:** edit a threshold in a test environment; verify the audit event contains actor, target, before/after, source, reason, and correlation ID.
2. **Automated change:** run a provisioning pipeline; verify logs record service account, pipeline run ID, and commit SHA.
3. **Denied change:** attempt a policy edit with an under-privileged account; confirm the denied attempt is logged if supported by the platform.
4. **Acknowledge:** trigger a test alert, ACK as on-call; verify the event records the right alert/incident, actor, timestamp, and assignee.
5. **Reassign:** transfer ownership to another team; verify both old and new owners are preserved.
6. **Silence:** create a silence with reason and expiry; verify matchers, creator, and start/end are logged separately and not confused with ACK.
7. **Resolve and close:** recover the metric, verify resolved notification delivery, and close the incident; confirm each event has its own state and timestamp.
8. **Redaction:** edit a contact point with a secret; check that audit records contain no tokens or sensitive webhook URLs.
9. **Retention and integrity:** query older events, verify delete permissions are restricted, and confirm archives can be restored.
10. **Pipeline interruption:** stop the log forwarder in a test environment; verify backlogs, log gaps, or export failures are detected and backfilled upon recovery.

A test checking only that an event appears in the UI does not prove the audit sink is durable. Verify records in central storage, modify/delete protections, retention, and queryability after the originating source has been altered or removed.

## 13. Common Governance Mistakes

- **Storing only current state:** makes it impossible to reconstruct who changed what. Store append-only before/after events.
- **Relying solely on Git:** misses UI/API edits and ACKs. Combine platform audit logs, CI/CD, and incident timelines.
- **Logging actor as generic `admin`:** removes accountability. Use individual identities or dedicated service accounts.
- **Omitting reason/change ID:** leaves no context for why a change happened. Require justifications and change links where needed.
- **Equating ACK with resolve:** causes incidents to be closed while faults persist. Keep separate states and events per action.
- **Using silences instead of ACK:** fails to record responder ownership. ACK belongs in the incident/on-call workflow.
- **Letting admins delete audit logs:** editors can erase their own evidence. Separate duties and use immutable storage where needed.
- **Storing full payloads and secrets:** turns the audit trail into a data leak vector. Redact and classify fields before writing.
- **Ignoring log loss:** leaves undetected audit gaps. Monitor pipelines and alert on log gaps.
- **Skipping denied-event tests:** unauthorized access attempts go unrecorded. Test success, denied, and failure paths.

## 14. Pre-Production Checklist for Auditing and ACK

- [ ] Event catalog covers rules, routing, contact points, permissions, silences, and incident actions.
- [ ] Audit events include event ID, UTC timestamp, actor, action, target, result, and source.
- [ ] Config changes record redacted before/after state, reason, and change/correlation ID.
- [ ] ACKs record actor, alert fingerprint/incident ID, timestamp, and assignee.
- [ ] ACK, assign, silence, resolve, and close are distinct actions.
- [ ] Git, CI/CD, Grafana audit/state history, and incident timelines are correlated.
- [ ] Actual audit log coverage and retention for your workspace/edition have been verified.
- [ ] Config editing rights are separated from audit storage deletion/admin rights.
- [ ] Append-only or immutable storage is implemented to the required assurance level.
- [ ] Secrets, tokens, sensitive payloads, and personal data are redacted.
- [ ] RBAC and service accounts follow least privilege.
- [ ] High-risk changes require approval and change references.
- [ ] Monitoring covers log drops, backlogs, export failures, and retention.
- [ ] Tested success, denied, ACK, silence, resolve, close, and audit pipeline recovery.
- [ ] Periodic reports and owners exist to respond to anomalous events.

Change history and acknowledgement records are only useful when they prove who did what and how operational state evolved. When audit events are standardized, ACKs are separated from silences and resolution, permissions are segregated, data is protected, and history sources are linked, operations teams can reliably reconstruct incidents and improve alerting governance from evidence.
