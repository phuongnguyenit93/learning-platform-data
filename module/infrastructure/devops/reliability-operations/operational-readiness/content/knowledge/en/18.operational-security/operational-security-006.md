# Verifying Audit Logs and Change Traceability

When a production configuration changes, an administrative privilege is granted, or business data is modified, operations teams must be able to answer who performed it, what action occurred, which resources were affected, how the change was approved, and whether the evidence remains trustworthy. If logs merely record a generic line like "configuration updated," the organization may know something changed yet cannot fully reconstruct the event or establish accountability.

Within the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, operational readiness assessment covers ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response. Audit logs and change traceability are critical evidence for safe operations: they support incident investigation, privileged action detection, procedural change verification, and proving system state at a point in time.

This lesson explains how to distinguish audit logs from operational logs, design accountable events, cover change sources, protect log integrity, manage permissions and retention, test collection pipelines, investigate change chains, and prepare evidence for Operational Readiness Review (ORR).

## 1. What Do Audit Logs Prove?

An audit log is a structured record of an action or event significant to security, access permissions, configuration, data, or system control state. Its primary purpose is producing trustworthy evidence to answer questions about accountability, sequence, scope, and outcome.

A useful audit event must answer:

- Who or which component initiated the action?
- Which identity was actually used to execute the action?
- What action occurred and on which resource?
- Was the action requested, permitted, denied, or completed?
- When did the event occur and which system recorded it?
- Which request, incident, or change record does the change belong to?
- What approval or policy decision was involved?
- Was evidence altered, deleted, or lost during collection?

Audit logs serve security investigations, root-cause analysis, change audits, permission reconciliation, compliance attestation, and incident timeline reconstruction. They do not automatically prove an action was valid from a business standpoint; logs must be reconciled against policies, approvals, and desired state.

### Distinguishing Audit Logs and Operational Logs

| Log Type | Purpose | Examples |
|---|---|---|
| Operational/application log | Diagnose application behavior and errors | Request timeout, slow query, worker retry |
| Security log | Detect and investigate security-relevant activity | Failed login, policy deny, suspicious access |
| Audit log | Record accountable actions and state changes | Role grant, policy edit, config change, resource deletion |
| Access log | Record access to endpoints or resources | HTTP method, route, status, client identity |
| Change/deployment record | Record requests, approvals, plans, and change outcomes | Change ticket, release ID, approval, rollout status |

These data types may be stored on the same platform, but purpose, schema, access controls, and retention must remain distinct. An application log line does not replace an audit event if it lacks actor, target, outcome, or integrity guarantees.

### Requested Events vs. Actually Succeeded Events

Distinguish at minimum:

- The requested action.
- Authentication and authorization decisions.
- The executed action.
- The final outcome or failure status.

For instance, a "role assignment requested" entry does not prove the permission was granted. Accurate investigation requires an outcome event or final operational state. Similarly, a resource deletion command might be accepted yet fail during execution.

## 2. Defining Risk and Required Audit Scope

Not every operation requires the same level of detail. Start with risk: which actions can alter permissions, data, availability, security configurations, or recovery capability?

### Critical Event Categories

- Authentication: successful/failed logins, MFA, sessions, token issuance/revocation.
- Authorization: role grants/revocations, policy changes, permission grants/denials, and group changes.
- Privileged access: break-glass usage, elevation, impersonation, and admin operations.
- Configuration: feature flag, routing, timeout, network policy, and runtime setting changes.
- Infrastructure/control plane: creating, modifying, or deleting resources, firewalls, IAM, storage, and networks.
- Release/deployment: builds, artifact promotions, approvals, rollouts, rollbacks, and release edits.
- Data access/change: sensitive data access, record updates/deletions, schema migrations, and exports.
- Secrets/keys/certificates: secret reads, rotations, issuance, revocations, and policy changes.
- Backup/recovery: creating, deleting, restoring, or changing retention or access permissions on backups.
- Security controls: altering audit policies, logging configurations, encryption, and alert rules.
- Administrative operations: changing tenants, accounts, quotas, ownership, or service settings.

### Scoping by Asset and Trust Boundary

Inventory systems capable of making or altering state:

- Cloud accounts, subscriptions/projects, and control planes.
- Identity providers, directories, IAM, and privileged access management.
- Kubernetes API servers, cluster control planes, and admission policies.
- CI/CD platforms, source repositories, and artifact registries.
- Databases, data warehouses, object storage, and message brokers.
- Secret managers, KMS, PKI, and certificate authorities.
- DNS, load balancers, firewalls, service meshes, and network controls.
- Applications with administrative functions or business data mutation capabilities.
- Backup vaults, log platforms, and audit storage systems.

For each source, identify which events are emitted, where they are collected, the owner, criticality, and how completeness is verified.

### Defining Mandatory Audited Actions

An audit matrix may include:

| Action | Actor/Target to Know | Outcome to Record |
|---|---|---|
| Grant admin permission | Requester, approver, granted principal | Grant success/failure, role, and scope |
| Edit network policy | Identity, cluster/account, policy resource | Changed values, version, and enforcement result |
| Deploy release | Pipeline identity, approver, service, and artifact | Release ID, digest, environment, and rollout result |
| Access secret | Workload/user, secret reference, and key version | Allow/deny, purpose, or policy decision |
| Modify critical data | Actor/service, record reference, and operation | Outcome, change/operation ID, and audit reference |
| Restore backup | Executor, backup point, and target | Approval, restore job, timestamp, and validation result |
| Modify audit policy | Actor, policy, and destination | Old/new values, approval, and collection status |

For high-risk actions, record denied attempts as well. Failed access attempts can indicate probing, privilege abuse, or misconfiguration.

## 3. Designing an Audit Event Schema

A consistent schema enables correlating events across sources and tracing a change end-to-end. Field names may vary by platform, but meanings must be standardized and documented.

### Core Fields

| Field | Meaning |
|---|---|
| `event_id` | Unique event identifier supporting deduplication |
| `event_time` | Timestamp when the action occurred at the emitting source |
| `observed_time` | Timestamp when the collection system received the event |
| `actor` | Identity initiating the action |
| `effective_principal` | Identity actually holding permission to execute |
| `actor_type` | Human, service, workload, automation, or system |
| `action` | Standardized action, e.g., `iam.role.grant` |
| `target` | Affected resource, including type and appropriate identifier |
| `outcome` | Success, failure, denied, partial, or pending |
| `source` | Emitting system, service, account, cluster, or component |
| `reason` | Provided justification or purpose, if applicable |
| `change_id` | Associated change/incident/request ID |
| `approval_ref` | Reference to approval or policy decision |
| `request_id`/`trace_id` | Correlation with requests and telemetry |
| `before`/`after` | Before/after changes within permitted logging scope |
| `client_context` | Appropriate access source, session, or network context |

### Actor and Effective Identity

In automated systems, the requester and executing identity may differ. For example, an engineer approves a release, a pipeline identity deploys the artifact, and a Kubernetes service account updates the workload. This chain must be captured so actions are not blindly attributed solely to a machine account.

For impersonation or delegated access, record the original actor, impersonated principal, delegation scope, and reason. Do not record only the final account name if doing so obscures who initiated the action.

### Structured Actions and Targets

Actions should use stable, groupable names free of dynamic values. Targets must indicate resource type and an identifier sufficient to locate the exact object. Avoid free-text messages like "user changed settings."

Example:

~~~json
{
  "event_id": "evt-01J8X...",
  "event_time": "2026-12-01T10:15:30.421Z",
  "observed_time": "2026-12-01T10:15:30.610Z",
  "actor": {
    "id": "user-ref-284",
    "type": "human"
  },
  "effective_principal": "iam:role/platform-admin",
  "action": "iam.role.grant",
  "target": {
    "type": "service-account",
    "id": "orders-prod-worker"
  },
  "outcome": "success",
  "source": "identity-control-plane",
  "change_id": "CHG-4821",
  "approval_ref": "APR-1902",
  "request_id": "req-7d8c"
}
~~~

This is an illustrative schema example. Never include raw secrets, tokens, or personal data in events. Use access-controlled references when linking to user profiles or change records.

### Recording Before/After Safely

For configuration or policy changes, before/after values aid accurate investigation. However:

- Record only fields needed to explain the change.
- Mask or strip secrets, credentials, and personal data.
- For large payloads, store version/hash/references instead of copying full payloads.
- Specify whether the operation is add, remove, replace, or patch.
- Preserve data types and semantics to avoid misleading comparisons.

Audit logs should not become a secondary copy of the entire database. The goal is controlled evidence of change.

## 4. Tracing the Change Chain from Request to Production State

A change often traverses multiple systems: request, review, approval, pipeline, deployment platform, and runtime. Traceability is the ability to link those steps with IDs and evidence.

### Reference Change Chain

~~~mermaid
flowchart LR
    A[Change request] --> B[Review and approval]
    B --> C[Versioned commit or configuration]
    C --> D[CI build and checks]
    D --> E[Artifact digest]
    E --> F[Deployment event]
    F --> G[Runtime/configuration change]
    G --> H[Verification and sign-off]
~~~

At each step, preserve references:

- Change/request ID.
- Pull request or commit ID.
- Reviewer and approver.
- Pipeline run ID.
- Artifact version/digest.
- Deployment ID and target environment.
- Runtime resource/version.
- Post-change verification results.
- Incident ID if the change occurred during an incident.

Not every change originates from a pipeline. Console operations, direct API calls, manual SQL, or break-glass actions need dedicated audit events linked to change/incident records. If an emergency change lacks prior approval, document the reason and require post-review per policy.

### Distinguishing Desired State and Actual State

Repositories/IaC describe desired state; audit events record actions; runtime inventories or configuration snapshots show actual state. All three sources must be reconciled.

For instance, a commit may declare a new firewall rule yet the deployment fails. Conversely, an engineer may alter a firewall directly outside IaC. Checking only the repository misses configuration drift.

Maintain:

- Desired version/commit.
- Actual applied state.
- Audit events showing who/what made changes.
- Drift detection results.
- Decisions to codify manual changes back into IaC or accept an exception.

### Change Correlation

Change IDs should propagate into pipelines, deployment metadata, and audit events where supported. Where end-to-end propagation is not possible, maintain clear ID mappings so the full chain can be queried.

Never reuse a single ID across unrelated requests or deployments. Each event needs a unique event ID; the change ID serves as the correlation key linking to the same change request.

## 5. Ensuring Integrity and Preventing Audit Log Tampering

Audit logs have value only when anyone with an incentive to alter evidence cannot quietly edit or delete them. In particular, workload admins must not simultaneously hold full control over the audit store for that workload.

### Separating Administrative Domains

Design considerations:

- Ship logs to an independent account/project or security boundary.
- Separate log write permissions from read, query, and delete permissions.
- Workload producers cannot delete collected logs.
- Production admins cannot alter retention or audit policies without creating an independent trail.
- Break-glass for the log platform requires dual control and dedicated auditing.
- Replicate or archive copies outside the source system's failure domain.

### Append-Only and Immutable Storage

Use append-only storage, WORM, object locks, or retention locks as supported by the platform. Determine:

- For how long can logs be appended without being modified or deleted?
- Who can alter retention or legal holds?
- Can an entire bucket/account be deleted by a single identity?
- Are copies independent from the source system's keys and admins?
- How are policy-mandated deletions handled if a log contains restricted data?

Immutability must be tested with actual permissions and operations in a suitable environment. Simply toggling a setting without checking administrative permissions does not prove tamper resistance.

### Hash Chains and Signatures

Some systems use hash chains, signed manifests, or digital signatures to detect tampering:

- Each batch/event receives a checksum/hash.
- Record hashes may include the previous hash to form a chain.
- Manifests are signed using an independently protected key.
- Verifiers validate signatures and continuity.

These mechanisms help detect modifications, but require protecting signing keys, managing rotation, and performing independent verification. Hash chains alone do not stop someone with permission to delete the entire chain unless independent anchors or copies exist.

### Protecting the Collection Pipeline

Integrity must cover transit as well:

- Use secure transport and authenticate emitters.
- Control agent/collector identities.
- Record event IDs, sources, and ingestion metadata.
- Detect duplicates, out-of-order events, and gaps.
- Use durable buffering/batching when destinations are temporarily unavailable.
- Alert when an audit source stops emitting or volume drops abnormally.

Never let a silent collector failure drop audit events over extended periods.

## 6. Centralized Collection and Reliable Event Processing

Each source may have distinct formats and delivery semantics. Pipelines must normalize events while preserving raw data needed for investigation.

### Pipeline Steps

1. Source emits an audit event.
2. Agent/API/collector receives the event and authenticates the source.
3. Buffer or queue retains events during downstream slowdowns.
4. Parser/normalizer maps fields to a unified schema.
5. Redaction removes unauthorized data.
6. Enrichment adds service, account, environment, and source metadata.
7. Events are written to an integrity-controlled audit store.
8. Rules/alerts detect anomalous behavior or gaps.
9. Archival/replication retains data per policy.

### Preserving Source Semantics

Normalization must not discard meaningful source fields. Retain source events or raw references per policy so discrepancies can be reconciled if a parser errs. Record parser/schema versions and ingestion timestamps so transformation rules remain traceable.

### Duplicates and Delivery Semantics

Some sources resend events if acknowledgements are missed. Deduplicate using event IDs or source sequences. If a source lacks stable IDs, design a documented composite key and acknowledge its limitations.

Do not discard duplicates without counting them. Spikes in duplicates can signal retries, collector issues, or attacks. Also never assume events arrive in order; use source timestamps, sequence numbers, and causal references to reconstruct order.

### Detecting Log Loss

Monitor:

- Last event time per source.
- Ingestion lag and buffer utilization.
- Counts of events received, parse errors, drops, and persisted events.
- Sequence gaps where sources provide sequences.
- Unusual volume shifts over time or by event type.
- Collector health and exporter retries.

A silent source might indicate no changes occurred, or it might mean the audit agent stopped. Use heartbeats or expected-event policies for critical sources to tell them apart.

## 7. Time Synchronization and Timeline Reconstruction

Change investigations often combine events from identity providers, CI/CD, cloud control planes, databases, and applications. Skewed clocks or unclear timestamp semantics can distort timelines.

### Timestamp Fields

- **Event time:** when the source recorded the action.
- **Observed/ingestion time:** when the collector or backend received the event.
- **Processing time:** when the pipeline processed or normalized the event.

Store explicit timezones, preferring UTC, and preserve original timestamps. Differences between event time and ingestion time help reveal pipeline delays.

### Clock Synchronization

- Synchronize hosts, nodes, container runtimes, and appliances via NTP or equivalent.
- Monitor clock offset/skew.
- Never overwrite event timestamps with ingestion time.
- Record source sequences or versions where possible.
- Use request/trace/change IDs to establish causal relationships.

Close timestamps do not prove causality between two actions. For asynchronous events or distributed systems, combine IDs, sequences, approval references, and dependencies to reconstruct exact ordering.

## 8. Audit Log Access Permissions and Data Protection

Audit logs can contain employee identities, network addresses, resource names, access details, and change specifics. Access must suffice for investigation without becoming overly broad.

### Access Roles

- Producer: permitted only to write events to designated endpoints/streams.
- Platform operator: manages the pipeline with constrained permissions.
- Investigator/auditor: searches and reads data within approved scope.
- Security administrator: manages policies and investigates privileged actions.
- Retention administrator: manages lifecycle/retention under a separate workflow.

Never grant audit-record edit/delete permissions to regular users or event-emitting workloads. Administrators of the log store must themselves be independently audited.

### Protecting Sensitive Data

- Never log plaintext passwords, access tokens, private keys, session cookies, or secrets.
- Limit storing raw requests/responses containing personal data.
- Mask sensitive fields and control before/after contents.
- Use references instead of copying profile data when sufficient for investigation.
- Encrypt in transit and at rest.
- Restrict exports/downloads and audit access to audit logs.
- Use sanitized data in test environments.

Audit logs must be protected from both tampering and unauthorized viewing. Investigators should see only data required for their task.

## 9. Defining Retention and Log Lifecycle

Retention must balance investigation needs, auditing, storage obligations, cost, and privacy policies. No single retention period fits all audit event types.

### Basis for Determining Retention

- System criticality and action types.
- Potential delay before discovering incidents.
- Investigation, audit, and access review cycles.
- Contractual requirements, internal policies, and applicable regulations.
- Storage, query, and archival capabilities.
- Legal hold or evidence preservation requirements.
- Data deletion and personal information handling procedures.

### Hot, Warm, and Archive Tiers

Tiering options:

- Hot: recent data requiring fast queries during alerts or incidents.
- Warm: historical data queried periodically.
- Archive: infrequently accessed data kept for retention compliance.

Test retrieving archive data within required investigation timelines. An archive taking several days to restore may be unsuitable for incidents demanding responses within hours.

### Policy-Based Deletion

Retention policies must be enforced consistently and audited. Legal holds or incident preservation can pause deletion under proper authority. Upon expiration, delete or anonymize per policy; log completion without retaining the deleted payload.

Do not let investigators arbitrarily extend retention or copy data to uncontrolled personal storage.

## 10. Querying and Investigating a Change

When an unexpected configuration or privilege appears, reconstruct the event chain across sources instead of searching for a single log message.

### Investigation Workflow

1. Identify the resource, change type, and discovery time.
2. Search audit events by target ID, action, and event time.
3. Identify actor, effective principal, source, and outcome.
4. Locate change ID, approval reference, incident ID, or request ID.
5. Open the associated change record, pull request, commit, and pipeline run.
6. Check artifact digest, deployment event, and runtime version.
7. Compare desired state against actual state.
8. Inspect prior/subsequent events to establish initial state and follow-on changes.
9. Cross-reference logs, traces, and metrics if impact assessment is needed.
10. Document evidence references, conclusions, gaps, and owners.

### Questions to Answer

- Did the change occur within an approved change window?
- Did the executor hold the right role and scope?
- Did approval precede the action and apply to the exact resource?
- Does the deployed artifact/config match the approved commit?
- Were there direct console/API actions outside the pipeline?
- Was the change verified after being applied?
- Did subsequent actions revert or overwrite the change?
- Were there gaps in the audit pipeline during the relevant window?

### Avoid Conclusions Beyond the Evidence

An audit event can show which credential was used, yet may not prove which individual acted if the credential was shared or stolen. Correlate MFA/sessions, privileged access records, endpoint context, and change approvals. Clearly state what is confirmed, what is inferred, and what evidence is missing.

## 11. Alerting and Detecting Anomalous Behavior

Audit events can drive policy- or behavior-based alerts. Alerts should tie to actionable responses rather than notifying on every valid routine change.

### Scenarios to Monitor

- Admin privilege grants or privilege escalations outside change windows.
- Break-glass or impersonation usage.
- Changes to IAM, network policies, audit policies, or retention.
- Disabling logging, altering destinations, or narrowing event scope.
- Deleting logs, backups, keys, or critical resources.
- Anomalous secret access or access from unexpected workload identities.
- Direct production changes bypassing pipelines.
- Repeated denied access attempts or unusual logins.
- A critical source ceasing to emit audit events.
- Ingestion lag, parse failures, or event drops exceeding thresholds.

### Alerts Need Context

Each alert should include:

- Event/action and target.
- Actor/effective principal.
- Source/account/environment.
- Change/approval reference if available.
- Event and ingestion timestamps.
- Query link to related events.
- Severity, owner, and runbook.

Never embed full payloads or personal data in notifications. Send controlled references to the audit system so authorized personnel can open details.

### Reducing False Positives

Correlate against change calendars, deployment events, automation identities, and policies. However, a valid change ID does not automatically prove an action is safe; still verify actor, target, scope, and outcome.

## 12. Verifying Audit Capabilities End-to-End

Audit readiness must be tested via controlled actions. Simply turning on logging or seeing events in a dashboard does not prove all critical sources are covered and protected.

### Test Scenarios

- Grant and revoke a test role; verify actor, target, scope, and outcome.
- Execute a config change via pipeline; link change ID to commit, artifact, and deployment.
- Execute an authorized out-of-pipeline change in a test environment; verify audits detect the direct source.
- Attempt a denied action; verify the denied event is logged.
- Perform a procedural break-glass test; verify approval and separate auditing.
- Perform a test database/schema change; verify actor, target, and change reference.
- Read a test secret; verify the event does not expose the secret value.
- Simulate a collector/backend outage; verify buffering, retries, and gap alerts.
- Inject duplicate or out-of-order events; verify handling and provenance preservation.
- Check clock offsets and event/ingestion time deltas.
- Attempt to edit/delete audit records using an unauthorized role.
- Test retention, legal hold, and archive retrieval.
- Restore or verify an audit copy per runbook.

### Acceptance Criteria

- All in-scope critical actions emit audit events.
- Events contain actor, effective identity, action, target, outcome, and timestamp.
- Change/approval/deployment references correlate where applicable.
- Denied actions and privileged operations are logged.
- Audit events reach the independent store within target latency.
- Gaps, drops, parse errors, and ingestion lag are detected.
- Workload producers cannot alter/delete stored evidence.
- Read, export, and retention rights are controlled and audited.
- Secrets and sensitive data are masked.
- A change can be queried and reconstructed end-to-end.

## 13. Runbook When Audit Logs Are Missing or Show Signs of Tampering

If an audit source goes silent, ingestion lag spikes, or changes appear without evidence, treat it as both an operational and security issue.

1. Identify the source, last event timestamp, and affected resource scope.
2. Check agents/collectors, network, buffers, credentials, and destinations.
3. Check whether audit policies were altered or disabled.
4. Reconcile source events against ingestion counts, sequences, and archives.
5. Preserve relevant logs, snapshots, and evidence per incident procedures.
6. Determine what changes may have occurred during the gap.
7. Check actors, privileged sessions, change records, and runtime state.
8. Escalate to security/incident owners if signs of tampering or unauthorized access appear.
9. Restore the pipeline or policy via approved procedures.
10. Verify new events are collected and document any unrecoverable gaps.
11. Record timelines, impact, evidence references, and corrective actions.

Never manually delete, alter, or fabricate audit events to make a timeline appear continuous. If evidence is missing, document the gap and its impact on conclusions.

## 14. Example: Tracing a Production Permission Change

Suppose a service account suddenly gains permission to read payment worker secrets. An IAM alert flags a new role binding. The on-call responder must determine whether this is a valid change or unauthorized activity.

Workflow:

1. Open the audit event and identify actor, effective principal, target service account, role, and scope.
2. Use the change ID to locate the approval and change justification.
3. Check whether a pull request/IaC commit declared this role binding.
4. Locate the pipeline run, artifact/config version, and deployment event.
5. Reconcile actual IAM state against desired state in the repository.
6. Check secret access audits to see whether the service account read secrets.
7. Verify the event came from the IAM control plane and a copy reached the independent audit store.
8. If there is no approval or the change bypassed IaC, trigger the incident/security runbook, restrict permissions per authority, and preserve evidence.
9. After remediation, verify the role binding matches desired state and monitor subsequent access.
10. Record conclusions, owner, corrective actions, and related access reviews.

The audit event identifies who/which credential created the role binding; approvals and pipeline records show whether it was authorized; secret access logs show whether the new privilege was used. Combining sources establishes both the change and its impact.

## 15. Evidence Required in Operational Readiness Review

ORR must confirm the system can record, protect, search, and use audit logs to investigate production changes.

| Evidence | What to Confirm |
|---|---|
| Audit scope matrix | Sources, resources, critical actions, and owners |
| Event schema | Event ID, actor/effective principal, action, target, outcome, timestamp |
| Change traceability | Links across requests, approvals, commits, pipelines, artifacts, and deployments |
| Source coverage | IAM, control planes, CI/CD, databases, secrets, networks, and app admin |
| Collection pipeline | Agents/collectors, buffers, normalization, delivery, and health |
| Integrity controls | Append-only/immutable storage, privilege separation, and independent copies |
| Access policy | Producer, investigator, administrator, and export permissions |
| Retention policy | Hot/archive tiers, legal holds, and deletion workflows |
| Time synchronization | UTC, clock skew, and event/ingestion timestamps |
| Alerts/rules | Privilege changes, audit disablement, direct prod changes, and source silence |
| Verification reports | Results of event, tamper/access, gap, and restore tests |
| Runbooks/ownership | Investigation, evidence preservation, owners, and escalation |

### ORR Questions

- Are critical actions logged across every change-producing source?
- Do audit events include actor, effective identity, action, target, outcome, and timestamp?
- Can changes be traced from change request to actual production state?
- Are console, direct API, and break-glass actions recorded?
- Can producers or production admins alter/delete audit logs?
- Are source silence, event drops, and ingestion lag detected?
- Who holds permissions to query, export, alter retention, and manage keys?
- Do logs avoid storing unnecessary secrets or personal data?
- Can timelines be reconstructed when systems experience clock skew?
- Have on-call staff practiced investigating a change end-to-end?

If a production change cannot be linked to an actor, approval, and actual state, ORR must document the gap, assess risk, and require mitigations before handoff.

## 16. Pre-Handoff Checklist

Before confirming audit logging and change traceability readiness:

- [ ] Change-emitting sources and critical actions are cataloged.
- [ ] Audit scope has clear owners and trust boundaries.
- [ ] Schema includes event ID, event/ingestion time, actor, effective principal, action, target, and outcome.
- [ ] Human actions, automation, and delegated/impersonated access are distinguished.
- [ ] Changes capture appropriate before/after or version/hash references with sensitive data masked.
- [ ] Change IDs correlate approvals, commits, pipelines, artifacts, deployments, and verifications.
- [ ] Direct out-of-pipeline operations and break-glass actions emit audit events.
- [ ] Audit sources use buffering/retries and detect gaps, duplicates, parse errors, and ingestion lag.
- [ ] Audit storage is independent of production admin domains with appropriate immutability controls.
- [ ] Producers cannot modify/delete stored events.
- [ ] Read, export, retention, and key management permissions are separated.
- [ ] Timestamps follow a unified standard and clock skew is monitored.
- [ ] Retention, archival, legal hold, and deletion policies are approved.
- [ ] Alerts cover privilege changes, audit disablement, and source silence.
- [ ] Runbooks guide evidence preservation and investigation.
- [ ] End-to-end change traceability has been tested and results stored for ORR.

## Conclusion

Audit logs are valuable when they record who did what, on which resource, when, with what outcome, and under what request/approval. Change traceability must connect those records to commits, pipelines, artifacts, deployments, and actual state to uncover out-of-process changes.

For evidence to remain trustworthy, protect emitters and pipelines, store audits in an independent administrative domain, separate permissions, detect gaps, synchronize clocks, and manage retention. When on-call responders can query a production change from request to outcome while proving logs cannot be quietly altered or deleted, the organization has a stronger foundation for incident investigations and Operational Readiness Review decisions.
