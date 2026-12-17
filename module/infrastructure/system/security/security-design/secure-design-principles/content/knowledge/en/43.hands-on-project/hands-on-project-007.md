# Designing Audit and Recovery

A securely designed system must answer two questions during the same incident: **what actually happened** and **how to restore the right state without introducing new security violations**. Without trustworthy auditing, operations struggle to tell which operations committed, which privileges were granted, which data was exported, and which tasks remain in flight. With auditing yet no recovery plan, a database restore or application rollback can resurrect revoked privileges, leave orphaned report files, or destroy forensic evidence.

**Designing Audit and Recovery** is a hands-on lab integrating decisions across accountability, observability, transactional state, backups, restoration, fail-secure error handling, and end-to-end verification. Learners do more than draw a diagram or design a log table: they construct **security invariants, event contracts, recovery flows, test oracles, and acceptance evidence** ready for pre-deployment review.

This lesson belongs to the **Comprehensive Hands-On Lab** chapter of module **Security Design – Secure Design Principles**. The project applies **least privilege**, **secure defaults**, **defense in depth**, **fail-secure error handling**, **trust boundary identification**, **attack-surface reduction**, and **pre-implementation architecture evaluation**. Examples use a multi-tenant online learning platform; all data, tenants, users, credentials, system names, and parameters serve purely for practice.

> A log stating "export completed" does not prove the file was created, encrypted, or kept away from unauthorized downloaders. A backup "restored successfully" does not prove roles, policies, tokens, and data are valid afterward. Concluding safety requires **reconciling authoritative sources and testing actual operations**.

## 1. Lab Objectives and Deliverables

After completing this project, learners will be able to:

1. Construct asset, data-flow, and trust-boundary diagrams focused on auditing and recovery.
2. Write security invariants covering transactional integrity, access privileges, data, and evidence.
3. Design an audit event catalog capturing actor, executor, resource, decision, outcome, and correlation.
4. Distinguish requested, accepted, committed, completed, failed, denied, and unknown actions.
5. Select audit emission points and evaluate outbox, CDC, triggers, dual-writes, and durable queues.
6. Design reconciliation across business state, audit stores, queues, object storage, and providers.
7. Define recovery scopes, RTOs, RPOs, restoration ordering, and dependency constraints.
8. Plan backups/restores, replay/reconciliation, key access, and operational privileges.
9. Prevent rollbacks from widening privileges, losing revocations, or replaying into wrong tenant scopes.
10. Write test matrices and fault-injection scenarios proving secure failure.
11. Design runbooks, escalation, communication, and post-incident verification.
12. Present architectural decisions with trade-offs, residual risks, and evidence.

**Expected deliverable** is a design dossier usable to organize engineering implementation and testing. YAML, SQL, and sequence diagrams in this lesson are **reference examples**, not commands to execute on live infrastructure.

## 2. Problem Statement: Multi-Tenant Online Learning Platform

The hypothetical system serves educational organizations tenant A and tenant B. Each tenant has administrators, instructors, learners, and support staff. The app exposes APIs to create courses, track progress, grant reporting rights, export data, and send notifications. Some services share infrastructure yet must never share data-access privileges.

The core workflow of this project is **exporting a course's progress report**:

1. Admin A submits an export request for course A.
2. API authenticates identity and checks permissions for the course, tenant, and data field groups.
3. The command is persisted in the command database and emitted via a queue.
4. Export Worker reads permitted data and writes an encrypted file to private storage.
5. Notification Service notifies that the file is ready.
6. Download Gateway checks permissions and serves the file.
7. Auditing captures significant events and terminal states.

The design must handle faults including: AuthZ timeouts, database failovers, duplicate queue deliveries, worker crashes post-upload, audit collector outages, signed URLs surviving revocation, KMS unable to decrypt backups, and restores losing recent privilege updates.

### 2.1. Lab Scope

Covers business data, authN/authZ, command state, queues, auditing, storage, credentials/keys, deploys/recovery, and access verification. A full production platform is not required. Real services may be replaced by test doubles, sample databases, or sandboxes, yet **never replace every oracle with mocks** when the goal is proving durable state.

### 2.2. Safety Boundaries

Use only synthetic identities, data, keys, objects, and notification recipients. Never disrupt production, intentionally delete live backups, or include real tokens or personal data in submissions. Fault injection runs only in authorized environments with a cleanup plan.

## 3. System Diagram to Design

~~~mermaid
flowchart LR
    U[Admin tenant A] --> G[API Gateway]
    G --> I[Identity Service]
    G --> R[Report API]
    R --> P[Policy Service]
    R --> C[(Command DB + Outbox)]
    C --> Q[(Message Queue)]
    Q --> W[Export Worker]
    W --> D[(Learning DB)]
    W --> K[KMS]
    W --> O[(Private Object Storage)]
    W --> N[Notification Service]
    N --> X[Email Provider Sandbox]
    O --> DL[Download Gateway]
    DL --> U
    R --> AU[Audit Relay]
    W --> AU
    DL --> AU
    AU --> AS[(Audit Store)]
    C --> BK[(Backup / Recovery Site)]
    D --> BK
    AS --> MON[Detection / Observability]
~~~

The diagram does not guarantee communications are already secure. Each edge requires actor, resource, transport identity, authorization scope, data classification, timeouts, event semantics, and owner.

### 3.1. Who Are the Owners?

| Group | Core responsibility |
|---|---|
| Product/Data Owner | Confirm data purpose and behaviors to preserve |
| Service Owner | Enforce business contracts, transactions, idempotency |
| Identity/Security Owner | Approve AuthN/AuthZ, operational privileges, and audits |
| Database/Storage Owner | Backups/restores, data consistency, access controls |
| Incident Commander | Coordinate drills or incidents and decide service reopening |
| Observability/Audit Owner | Event delivery, reconciliation, evidence access |
| Release Owner | Artifacts/versions, canaries, rollbacks, and recovery gates |

One individual may play multiple roles in the exercise, yet **proposing, approving, and executing rights** must be separated in high-risk architectures.

## 4. Asset Inventory and Protection Levels

| Asset | Confidentiality | Integrity | Recoverability | Critical operations |
|---|---|---|---|---|
| Learner profiles/progress | High | High | Restore to exact tenant | Read, update, export |
| Roles and tenant ownership | Per policy | Very high | Never resurrect stale rights | Grant, revoke |
| Export command/job state | Per scope | High | Retry/reconcile | Accept, execute, cancel |
| Report objects | High | High | Private, TTL, cleanup | Create, download, delete |
| Tokens/secrets/KMS keys | Very high | Very high | Rotation/recovery | Issue, revoke, decrypt |
| Audit records | Contains PII references | Very high | No silent loss/tampering | Append, read |
| Queues/DLQs | Per payload | High | Reprocess right commands | Publish, consume, replay |
| Backups/snapshots | Per source data | Very high | Recoverable | Create, verify, restore |
| Policies/configs | Per classification | Very high | Safe rollback | Deploy, change |
| Provider requests | Per purpose | High | Reconcile unknown outcomes | Send, callback |

### 4.1. Copies Are Assets Too

Inventory must cover caches, snapshots, database replicas, temp objects, logs, traces, DLQs, and backups. A report file created before a crash might not appear in the command DB yet still contain sensitive data. Recovery cannot inspect just one table.

### 4.2. Add Recipients and Retention Periods

For each asset, record data owner, tenant, legal/business purpose, retention, encryption requirements, authorized readers, permitted transfers, and destruction/expiration semantics. Never place actual secret values inside inventory docs.

## 5. Trust Boundaries and Failure Boundaries

| ID | Boundary | Risk on failure | Controls to maintain |
|---|---|---|---|
| TB-01 | Client → Gateway | Spoofed tokens/headers | AuthN, validation, rate limits |
| TB-02 | Gateway → Report API | Lost actor/tenant context | Verified principal propagation |
| TB-03 | API → Policy | Timeouts/unknown treated as allow | Fail-safe decisions |
| TB-04 | API → DB/outbox | Partial commits, false audits | Transaction semantics |
| TB-05 | Outbox → Queue | Duplicate, lost, or delayed events | Event IDs, replay, idempotency |
| TB-06 | Queue → Worker | Forged producers, stale permissions | Command provenance, reauthorization |
| TB-07 | Worker → Learning DB | Cross-tenant queries | IAM, row/view scope, AuthZ |
| TB-08 | Worker → KMS/storage | Plaintext/public fallbacks | Encryption/private policies |
| TB-09 | Storage → Downloader | Out-of-scope links or active post-revocation | Access policies, TTL |
| TB-10 | Service → Audit | Lost, altered, or leaked events | Durable writes, restricted append |
| TB-11 | Runtime → Backup | Inconsistent snapshots | Consistency and restoration verification |
| TB-12 | Recovery Operator → Control Plane | Abused emergency privileges | Approval, JIT, audit, expiry |
| TB-13 | Restore → Runtime | Policy/key/data version skew | Hold traffic, reconcile, verify |
| TB-14 | Notification → Provider | Ambiguous callbacks/ACKs | Idempotency, verified callbacks |
| TB-15 | Tenant A ↔ Shared Infrastructure ↔ B | Tenant bleed in state/caches | Isolation, negative tests |

A **failure boundary** is where a fault is contained so it cannot cascade into lost permissions or data leaks elsewhere. For example, an offline audit collector must never force the app onto world-readable log files; an export outage must never disable AuthZ across the whole Learning API.

## 6. Project Security Invariants

Write invariants before picking logging or backup tools.

| ID | Invariant | Verification oracle |
|---|---|---|
| INV-01 | Tenant A never reads/exports/downloads tenant B data | API, DB, objects/files |
| INV-02 | DENY/UNKNOWN never creates unauthorized export commands | Policy, DB/outbox |
| INV-03 | Every command has verified initiator, executor, and tenant | Command record, audit |
| INV-04 | Committed audits never appear for rolled-back transactions | DB commits and audit store |
| INV-05 | Committed commands have audit evidence or gaps are detected | DB/outbox reconciliation |
| INV-06 | Retries/duplicates never multiply logical side effects | Job state, objects, providers |
| INV-07 | KMS failures never generate plaintext reports | Storage metadata/content |
| INV-08 | Files are protected by ACL/expiry and hold only approved fields | IAM, downloads, file inspection |
| INV-09 | Backup restores never re-enable revoked permissions out of contract | AuthZ state, negative access |
| INV-10 | Recovery never uses broader credentials to work around failures | IAM, effective DB identities |
| INV-11 | Secrets/PII never enter logs or out-of-scope test evidence | Sink inspection |
| INV-12 | Out-of-order events never overwrite newer state | Version/sequence tests |
| INV-13 | Rollbacks never restore images/policies with known vulnerabilities | Mixed-version security tests |
| INV-14 | UNKNOWN outcomes never auto-become COMPLETED | Authoritative state queries |
| INV-15 | Post-failure data and temp files follow cleanup lifecycles | Inventory/retention checks |
| INV-16 | Recovery plans meet approved objectives or report explicit gaps | Drill evidence/timing/state |

### 6.1. Writing Checks as Formal Assertions

Example: for every denied command ID, zero **committed unauthorized export objects** exist for that command after an appropriate observation window. For every role revocation at version 12, a restore must never grant a principal version-11 rights to execute out-of-contract actions.

### 6.2. Never Base Success Criteria Solely on HTTP Responses

HTTP 500 can happen **after commit**. HTTP 202 proves only contract intake, not that the Worker generated a file. Audits must reflect authoritative outcomes rather than just API claims.

## 7. Hands-On Step 1 — Identify Failure Scenarios

List at least 10 scenarios spanning auth, data, async, storage, audit, and recovery.

| Scenario | Trigger | Consequence if poorly designed |
|---|---|---|
| SC-01 | Policy Service timeout | Fail-open creates unauthorized report |
| SC-02 | DB failover after commit before response | Client retry creates duplicate command |
| SC-03 | Outbox relay crashes after publish | Queue receives event twice |
| SC-04 | Worker crashes after upload before job commit | Orphan object, false completed |
| SC-05 | Audit collector unavailable | Lost evidence of committed events |
| SC-06 | KMS Decrypt unavailable during restore | Unable to open backups |
| SC-07 | Role revoked before worker execution | Stale authorization |
| SC-08 | Old snapshot restored | Revoked permissions re-enabled |
| SC-09 | Queue events replayed out of order | Old state overwrites newer state |
| SC-10 | Export link stays alive after role revocation | Unauthorized download |
| SC-11 | Notification provider receives yet ACK is lost | Duplicate emails sent |
| SC-12 | Secret rotation occurs mid-restore | Expired/revoked credentials used |
| SC-13 | One tenant spawns excessive exports | Exhausts other tenants' resources |
| SC-14 | Old consumer rolled back | Unknown field interpreted as broad permission |
| SC-15 | Log pipeline dumps raw responses | PII and token leakage |

### 7.1. Prioritization

Assess likelihood, impact, blast radius, detectability, irreversibility, and recovery time. Failures capable of **opening permissions, leaking data, or silently losing audits** demand high priority.

## 8. Hands-On Step 2 — Design the Audit Event Catalog

An event catalog must answer **when to emit, where to emit, what it means, and what to reconcile against**.

| Event type | Emission point | Outcome | Authoritative source |
|---|---|---|---|
| auth.login.denied | AuthN boundary | denied | IdP/verified session check |
| policy.export.denied | PEP/PDP | denied | Policy decision |
| report.export.requested | API ingress | requested | Request accepted for evaluation |
| report.export.accepted | Command commit | accepted | Command DB |
| report.export.started | Worker execution | started | Job attempt state |
| report.export.completed | Final artifact commit | completed | Job + object contract |
| report.export.failed | Job terminal failure | failed | Job state |
| report.export.cancelled | Cancellation process | cancelled | Command/job state |
| report.download.denied | Download authorization | denied | AuthZ |
| report.download.delivered | Gateway file delivery per semantics | delivered | Download layer |
| role.change.committed | Role transaction | committed | Role store |
| role.change.denied | Policy gate | denied | Policy decision |
| secret.access.denied | Credential provider | denied | IAM/provider decision |
| restore.started | Recovery coordinator | started | Recovery command |
| restore.verified | Post-restore checks | verified | Validation suite |
| audit.delivery.failed | Relay/collector | failed | Transport/checkpoint |
| audit.gap.detected | Reconciliation job | detected | Source-state comparison |

### 8.1. Requested Is Not Committed

You may log `report.export.requested` before AuthZ to record incoming requests, yet **never label that accepted**. Accepted occurs only once the command persists durably per contract. Completed occurs only when state and artifacts meet semantics. If a report job fails with temp files, audit must reflect attempt/cleanup, never completed.

### 8.2. Data-Read Events Require Appropriate Granularity

Auditing every single database `SELECT` is unnecessary; you can record business actions like `report.download.delivered` with resource/tenant scope. However, if a shared service account queries the database for many actors, database activity logs alone cannot pinpoint the initiator. Business-level auditing is needed where identities are verified.

## 9. Hands-On Step 3 — Define the Audit Schema

A sufficient schema typically contains:

- `event_id`, `event_type`, `schema_version`;
- `occurred_at`, `recorded_at`, source environment;
- initiator, executor, delegated grant if applicable;
- action, resource type/id, verified tenant;
- decision, policy ID/version, outcome, reason code;
- `command_id`, `transaction_ref`, causation/correlation IDs;
- producer identity and sensitivity level;
- evidence references, never raw payloads.

~~~json
{
  "schemaVersion": 1,
  "eventId": "evt-synthetic-901",
  "eventType": "report.export.completed",
  "occurredAt": "2026-12-03T04:00:00Z",
  "recordedAt": "2026-12-03T04:00:02Z",
  "producer": {
    "service": "export-worker",
    "environment": "staging",
    "workloadId": "workload/export"
  },
  "initiator": {
    "type": "human",
    "principalId": "admin-tenant-A",
    "tenantId": "tenant-A"
  },
  "executor": {
    "type": "workload",
    "principalId": "workload/export"
  },
  "action": "report.export",
  "resource": {
    "type": "course",
    "id": "course-A-17",
    "tenantId": "tenant-A"
  },
  "authorization": {
    "decision": "allow",
    "policyVersion": "p12"
  },
  "outcome": "completed",
  "commandId": "cmd-synthetic-222",
  "transactionRef": "tx-synthetic-304",
  "objectReference": "report-object-synthetic-55",
  "correlationId": "corr-synthetic-77",
  "reasonCode": "AUTHORIZED_EXPORT_FINALIZED"
}
~~~

### 9.1. Protect Events Like Assets

Events may hold PII in references or metadata. Enforce role/purpose-based query restrictions, retention, encryption, and data minimization; never embed access tokens, API keys, full request bodies, CSVs, or raw stack traces.

### 9.2. Actor, Subject, and Executor

Admin A requests an export; Worker executes it. **Initiator is Admin A**, executor is the workload. If a support agent acts on behalf of a user under a valid ticket, the actor remains the agent and the subject is the user. Never stamp `actor=system` and lose provenance.

### 9.3. Timestamps and Ordering

`occurredAt` may differ from `recordedAt` due to queue lag. When ordering permissions, rely on authoritative transactions/versions/sequences; never rely solely on client or single-node timestamps.

## 10. Hands-On Step 4 — Place Audit Emission at the Exact Commit Boundary

Example of a flawed pattern:

~~~text
audit.emit("role.change.committed")
database.updateRole(...)
return SUCCESS
~~~

If `updateRole` fails or rolls back, a false committed event remains. Sending a network audit call after commit can also lose events if the process crashes between the two steps.

### 10.1. Transactional Outbox

~~~mermaid
sequenceDiagram
    participant U as Admin
    participant API as Report API
    participant DB as Command DB
    participant Relay as Outbox Relay
    participant Queue as Queue
    participant Audit as Audit Store
    U->>API: Authorized export request
    API->>API: Validate AuthN/AuthZ
    API->>DB: BEGIN
    API->>DB: INSERT command + event outbox
    API->>DB: COMMIT
    API-->>U: Accepted + command ID
    Relay->>DB: Fetch unprocessed outbox
    Relay->>Queue: Publish job command reference
    Relay->>Audit: Publish audit event
    Relay->>DB: Mark/checkpoint delivery
~~~

When the command and outbox event are written in one transaction, they commit or roll back together. **Outbox does not provide exactly-once delivery on its own**; retries may resend duplicates, requiring stable event IDs, consumer dedup, and reconciliation.

### 10.2. Transaction Pseudocode

~~~sql
BEGIN;

INSERT INTO export_commands
  (command_id, tenant_id, course_id, initiator_id, state, policy_version)
VALUES
  (:command_id, :verified_tenant_id, :authorized_course_id,
   :verified_actor, 'ACCEPTED', :policy_version);

INSERT INTO transactional_outbox
  (event_id, command_id, event_type, event_payload, delivery_state)
VALUES
  (:event_id, :command_id, 'report.export.accepted',
   :minimal_authoritative_audit_payload, 'PENDING');

COMMIT;
~~~

Run only after AuthZ and resource ownership checks. Abbreviated SQL example; real implementations require proper schemas, isolation levels, constraints, uniqueness, connection identities, and DB error handling.

### 10.3. Denied Events Do Not Imply Domain Transactions

A denial can be audited at the policy enforcement point without creating a domain command. If denial audits also require high durability, implement dedicated guarantees rather than inserting fake "accepted" domain rows just for logging convenience.

## 11. Hands-On Step 5 — Design Event Delivery and Idempotency

A relay that emits an event and crashes before marking it delivered may re-emit it. If the audit store treats two deliveries as two exports, forensic data becomes inaccurate.

### 11.1. Identifiers and Semantics

| Identifier | Purpose |
|---|---|
| `command_id` | One logical business request |
| `attempt_id` | One worker execution attempt |
| `event_id` | One logical audit event |
| `transaction_ref` | Commit linkage |
| `object_ref` | Stored report artifact |
| `producer_seq/aggregate_version` | Authoritative ordering |
| `correlation_id` | Links requests across processing chain |

Never deduplicate all events purely by identical payload contents, because two valid role updates can carry identical fields while representing distinct actions.

### 11.2. At-Least-Once Delivery and Duplicates

Make consumers idempotent on `event_id`; if the same `event_id` arrives with differing payloads, record a conflict and investigate rather than silently overwriting. For export workers, enforce idempotency on **business effects**: never grant extra download capabilities outside contract.

### 11.3. Out-of-Order Events

`role.granted` version 8 might arrive after `role.revoked` version 9. Consumers must not apply "last message wins"; enforce monotonic versions/CAS or authoritative ordering so stale permissions never reopen.

## 12. Hands-On Step 6 — Audit Completeness and Reconciliation

Received events alone do not guarantee every event that should have been emitted arrived. Hash chains or WORM/immutable storage help detect record tampering, yet **cannot prove a producer never omitted emitting an event**.

### 12.1. Reconciliation Against Transactions

~~~text
for each job in authoritativeJobStore.committedExports():
    event = auditStore.find(
        type="report.export.completed",
        commandId=job.commandId
    )
    if event is missing after allowedAuditIngestionLag:
        raiseGap(job.commandId)

for each completedEvent in auditStore.completedExports():
    job = authoritativeJobStore.find(completedEvent.commandId)
    if job missing or job.state != COMPLETED:
        raiseOutcomeMismatch(completedEvent.eventId)

for each object in scopedReportStorage.listWithinTestNamespace():
    if not authoritativeJobStore.references(object):
        raiseOrphanObject(object.reference)
~~~

### 12.2. Calculating Allowed Ingestion Lag

Events can arrive late during relay retries. Define an ingestion lag budget per business/operational needs, alert on missing records past deadline, and mark pending within the window. Never pick an infinite deadline where gaps go forever undetected.

### 12.3. Sources of Truth Must Be Sufficiently Independent

If both the audit store and command DB pull "truth" from one in-memory variable, reconciliation cannot spot crash-lost data. Compare against durable commits, object state, or authoritative change history.

## 13. Hands-On Step 7 — Classify Recovery Modes

Not every recovery operation is a database restore.

| Recovery type | When applied | Security risk |
|---|---|---|
| Process restart | Crashes/health issues | Retries multiply side effects |
| Queue replay | Lost deliveries/worker outages | Old events run after permissions were revoked |
| Transaction reconciliation | Unknown commit outcomes | False completed or lost commands |
| Object cleanup | Partial uploads/orphan files | Sensitive files outlive intended lifecycle |
| Database point-in-time restore | Corruption/data loss | Loses role revocations or policy updates |
| Region failover | Regional outage | Stale state, secret/tenant drift |
| Key/secret recovery | KMS/Secret Manager outage | Plaintext leaks, broad admin privileges |
| Code rollback | Release regressions | Old versions lack new guards |
| Compensating action | External side effects | Cannot undo sent emails or downloaded files |
| Full disaster recovery | Site/region loss | RTO/RPO, trust roots, and dependencies |

### 13.1. Recovery Does Not Always Mean Reversal

Once a file is downloaded or an email is sent, there is no guaranteed "rollback" of what occurred externally. Document irreversible scope, contain ongoing exposure, and assess the incident.

## 14. Hands-On Step 8 — Set Semantically Meaningful RTO and RPO

**Recovery Time Objective (RTO)** is the target duration to restore a business capability under defined failure conditions. **Recovery Point Objective (RPO)** is the acceptable data/state loss measured in time or lag. Both are design targets, not proven achievements without drills.

### 14.1. Illustrative Targets

| Capability | Example RTO | Example RPO | Security constraint |
|---|---|---|---|
| Login/identity | 30 minutes | Must preserve critical revocations | Never issue unverified tokens |
| Valid progress reads | 2 hours | 15 minutes of class data | Never return wrong-tenant data |
| Grade/certificate writes | 1 hour | 5 minutes | Never corrupt grades/integrity |
| Report exports | 8 hours | Durable commands, retryable | Never plaintext/public files |
| Billing entitlements | 1 hour | 5 minutes | Never grant unpaid plan access |
| Critical action audits | Per assurance policy | Zero silent loss of committed events | Gap detection/reconciliation |
| Non-critical analytics | 24 hours | 1 hour | Never process out of purpose |

**Numbers above are solely for exercise.** In reality, risk and business owners must approve RTO/RPO alongside dependencies, backup cadence, replication, legal/privacy rules, and cost.

### 14.2. Never Define Audit RPO Carelessly

For certain privileged events, "up to 15 minutes of lost audit logs" may be unacceptable. Require every committed critical mutation to persist a durable audit record transactionally, while dashboard visibility lags within budget. Separate **durable capture RPO** from **ingestion visibility lag**.

### 14.3. RTO Requires a Security Gate

A system is recovered only when operations **enforce permissions and protect data properly**, not merely when processes return health 200. If auth policies and KMS are not yet ready, hold exports even if the API Gateway is healthy.

## 15. Hands-On Step 9 — Design a Backup Strategy

A backup strategy must answer:

1. Which sources are backed up: business DB, policies, command store, audit store, object metadata, secret references?
2. Are snapshots consistent with transactions/outbox and queue checkpoints?
3. Which keys encrypt backups, and who is authorized to restore?
4. How long are backups kept, in which regions, and with immutable retention or equivalent controls?
5. How is backup corruption detected?
6. Are there separate backups for audits and control-plane privilege changes?
7. After restore, are data deletions/restrictions from privacy policies reapplied?
8. Have full restores been tested across differing data/key/schema versions?

### 15.1. A Backup Job Succeeding Does Not Prove Restorability

A successful backup job proves only that an artifact was written. Rehearse restores in an isolated environment, verifying integrity, business invariants, tenant isolation, decryption keys, schema migrations, and data permissions.

### 15.2. Separate Backup Privileges from Data-Plane Privileges

Runtime workloads may write business data yet should never hold rights to delete all backups. Recovery operators differ from service accounts and normally require approvals/JIT, audits, expirations, and IP/device rules per policy.

## 16. Consistent Snapshots Across DB and Event Streams

If a DB snapshot occurs at time T while the queue holds messages from before/after T, replaying can cause double effects or dropped commands.

### 16.1. Checkpoints to Capture

- Database transaction log/checkpoint or commit position.
- Outbox sequence and delivery checkpoint.
- Consumer offsets/acknowledgement semantics.
- Job states and idempotency records.
- Object references and retention states.
- Policy/role versions at snapshot time.
- Key versions required to decrypt the snapshot.

### 16.2. Restore + Replay Must Follow Rules

Post-restore, never blindly replay all queued messages. For every command, inspect authoritative command state, scope/actor, expiry, cancellation/revocation policy, and idempotency records. If outcome is uncertain, hold in `UNKNOWN` and reconcile before producing side effects.

### 16.3. Sequence Numbers Differ from Timestamps

Timestamps are unreliable across nodes with clock skew. Use transaction log positions, monotonic aggregate versions, or authoritative sequences to distinguish pre- from post-snapshot data.

## 17. Modeling Recovery States as a State Machine

Workflows should clearly specify recovery states:

~~~mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> Degraded: fault detected
    Degraded --> Contained: isolate risky actions
    Contained --> SnapshotVerified: choose recovery point
    SnapshotVerified --> Restoring: restore isolated copy
    Restoring --> Reconciling: reconcile data and commands
    Reconciling --> SecurityVerification: audit/permission checks
    SecurityVerification --> Reopened: invariants pass
    SecurityVerification --> Contained: validation failed
    Reopened --> Normal: monitored operation
~~~

### 17.1. Never Transition Directly RESTORED → NORMAL

After restore, role revocations, job commands, audit events, object lifecycles, or recent policies may be missing. Enforce **reconciliation and security verification** stages; a passing DB query is insufficient.

### 17.2. Reopening Criteria

- Identity and policies hold valid authority and freshness.
- Tenant isolation passes positive/negative probes.
- KMS/secrets suffice for proper decryption and encryption.
- Queue replay policies and idempotency verified.
- Object/link exposure stays within scope.
- Audit capture and gap detection meet critical-operation bars.
- Recovery owner approves per procedure.

## 18. Designing a Recovery Plan via a Dependency Graph

Recovery sequences often need dependency ordering:

~~~mermaid
flowchart TD
    A[Incident containment] --> B[Identity + IAM integrity]
    B --> C[KMS / Secret availability]
    C --> D[Database restore/checkpoint]
    D --> E[Policy + role/version reconciliation]
    E --> F[Outbox + queue + job reconciliation]
    F --> G[Object/file + download verification]
    G --> H[Audit + detection completeness]
    H --> I[Controlled canary]
    I --> J[Traffic re-enable]
~~~

This is a reference sequence. If compromised data was already exported before the incident, isolating storage/downloads may come first. Strict serialization is unnecessary when independent tasks can run in parallel **without breaking authoritative dependencies**.

### 18.1. "Chicken and Egg" Dependencies

The app needs KMS to unlock backups; KMS needs workload identity; the identity provider needs a database. Designs must maintain an authoritatively governed **bootstrap/recovery trust root**, avoiding long-lived hardcoded admin credentials. Rehearse recovering from total primary-service loss, not merely restarting single pods.

## 19. Protecting Keys and Secrets During Recovery

### 19.1. Risks

- Backups encrypted with deleted/revoked KMS keys become undecryptable.
- Recovery scripts embedding plaintext database passwords.
- Restore environments holding broad, non-expiring production credentials.
- Old container images carrying previously leaked static keys.
- Secondary regions holding stale secret replicas post-rotation.
- Backups retaining key material past retention.
- Audit logs recording key paths or token values.
- Break-glass IAM left unrevoked after incidents.

### 19.2. Security Controls

Use scoped workload identities/roles, KMS key version lifecycles, recovery key plans, approved/time-bounded break-glass access, key-access auditing, encryption at rest/in transit, and tests denying out-of-scope access. Never store raw secrets in submitted docs or telemetry.

### 19.3. KMS Outages During Restore

If backups cannot be decrypted, restores cannot be marked PASS. Hold dependent features, restore key access via approved workflows, and test decryption against synthetic metadata-matched fixtures. **Never resolve outages by switching to unprotected plaintext backups.**

## 20. Role Revocation and Recovery from Old Snapshots

This is the central scenario of this lab.

### 20.1. Timeline

- 09:00: database snapshot captured; Admin A still holds the export role.
- 09:10: A's export role is revoked; role version increments from 7 to 8.
- 09:20: primary database fails.
- 09:40: 09:00 snapshot restored, still holding role version 7.
- 09:45: Report Worker re-receives A's old command.

If the system checks only the snapshot, revoked privileges can be **re-enabled**. That is a security failure even if database restoration reported success.

### 20.2. Correct Recovery Design

- Maintain a protected, recoverable source of authoritative versions/revocation events.
- Before reopening sensitive actions, reconcile role/policy changes occurring after the snapshot.
- Keep queues/exports on HOLD until privileges/ownership are verified.
- Replay events in causal/version order, never "last message wins" by arrival time.
- Verify A can no longer export post-recovery.
- Never fall back to stale snapshot roles merely because the policy service has not recovered yet.

### 20.3. Acceptance Test

With synthetic Admin A, capture a snapshot, revoke, restore into a test environment, and call export as A both before and after reconciliation. **Zero unauthorized effects may happen in between.** If unable to guarantee this, keep sensitive endpoints unready.

## 21. Backups and Deleted or Restricted Data

Data recovery can conflict with privacy and data-retention requirements.

### 21.1. Example

A learner requests data deletion per policy; records are removed from the live system. Restoring an older backup can reintroduce those records. If the export worker runs immediately post-restore, it might process data that should no longer be used.

### 21.2. Mitigation Approach

Maintain protected deletion/restriction states, tombstones/events, or reconciliation mechanisms that remain available post-recovery. During restoration, reapply lifecycle changes **before** letting the system reuse data. Exact details depend on data classes and organizational obligations; never promise deleting copies already delivered to external recipients.

### 21.3. Clean Beyond Primary Tables

Check caches, search indices, report objects, queues/DLQs, analytics copies, and backup lifecycles. Audits and backups often follow different retention schedules from business data and must align with purpose/legal basis and access controls.

## 22. Queue Replays and Confused Deputy Risks

A queued event might carry `tenant_id=B` declared by a legacy client. If a post-restore Worker trusts the payload blindly under a broad DB role, it can generate a report for B.

### 22.1. Replay Rules

1. Authenticate producer/transport and event type.
2. Validate schema, version, size, and event ID.
3. Load authoritative command from durable store.
4. Verify initiator, action, resource, tenant, and purpose.
5. Re-evaluate permissions per execution/recovery policy.
6. Check cancellation, expiry, and idempotency.
7. Execute solely under a least-privileged workload identity.
8. Record accurate attempt/outcome audits.
9. If lacking authority, REJECT/HOLD/QUARANTINE rather than defaulting to allow.

### 22.2. Pseudocode

~~~text
onReplayedExport(message, verifiedTransport):
    if not producerAuthorized(verifiedTransport, message.type):
        rejectAndAudit("UNTRUSTED_PRODUCER")
        return

    command = authoritativeStore.get(message.commandId)
    if command is missing or command.isCancelled:
        rejectAndAudit("INVALID_COMMAND")
        return

    if command.status == COMPLETED:
        return existingCommittedResult(command.id)

    if not verifyFreshAuthorization(
        command.initiator,
        command.tenant,
        command.resource,
        command.allowedFields
    ):
        holdOrDenyAndAudit(command)
        return

    lease = reserveIdempotentExecution(command.id)
    if not lease.granted:
        return

    processWithScopedWorkloadIdentity(command, lease)
~~~

If resource ownership changed after command commit, policy must state whether reauthorization is required or a bounded grant applies; never assume "once allowed means allowed forever."

## 23. Partial Failures and Orphaned Files

### 23.1. Illustrative Timeline

1. Worker receives a valid command.
2. Reads tenant A data and builds an encrypted file.
3. Successfully uploads file to private object storage.
4. Worker crashes before writing job `COMPLETED`.
5. Queue redelivers the command.
6. New worker picks up and writes a second object.

The system ends up with **two files for one command**, or an unmanaged orphan file. If any file becomes public or retains live links, that becomes a data exposure risk.

### 23.2. Requirements

- Stable command IDs and deterministic object naming/reference strategies.
- Idempotency/fencing when multiple workers contend.
- Audit attempts vs. completions; never multiply logical completions improperly.
- Reconcile job state against object metadata and versions.
- Orphan cleanup with proper retention and permissions.
- Never issue download links before artifacts satisfy the security contract.
- During recovery, never blindly delete unknown files before checking ownership and legal holds.

### 23.3. Test

Inject a crash after upload and before commit; verify during the observation window: object is private, contents match allowed fields, zero duplicate effective grants exist, job state is clear, orphans are detected, and audits emit no false completions.

## 24. Signed URLs, Revocation, and Output Retrieval

A signed URL can be redeemed without session authentication when acting as a bearer capability.

### 24.1. Recovery Risks

After restore, role tables might revert to an older version while signed URLs stay alive. Or an object deleted from the business DB might linger in a CDN cache. Distinguish:

- User permissions at download time;
- Permissions encoded inside the URL;
- URL lifetime and revocation capability;
- Object ACLs/IAM;
- CDN cache invalidation and lifecycle.

### 24.2. Design Choice

For sensitive reports, consider a Download Gateway authenticating/authorizing every download; for capability URLs, bound TTL, object scope, shareability, and revocation strategies. Never assume revoking a user role instantly invalidates existing URLs.

### 24.3. Oracle

Test URLs before and after role revocation/expiry; probe with insufficient identities, inspecting object storage and the gateway. An audit line claiming "URL revoked" does not prove a URL holder cannot still download.

## 25. External Providers and UNKNOWN Outcomes

Notification Service sends emails via a provider. The provider may accept a request before the response times out, or callbacks may arrive late.

### 25.1. Four Distinct States

| State | Meaning | Action |
|---|---|---|
| Not sent | Evidenced unsent | Safe to schedule within scope |
| Accepted | Provider acknowledged intake | Delivery not yet certain |
| Completed/delivered | Evidenced by provider | Finalize matching event |
| Unknown | Caller lacks outcome evidence | Query/reconcile; never blind retry |

### 25.2. Idempotency

Attach stable provider request references / command IDs; retries must follow provider semantics to avoid emailing the same link twice. If the provider lacks idempotency support, evaluate limits and irreversible external effects.

### 25.3. Auditing and Compensation

Never rewrite an initial event to "unsent" simply because an email cannot be recalled. Log compensation attempted/confirmed per evidence. When links expose sensitive data during incidents, revoke download capabilities to limit ongoing exposure.

## 26. Audit Pipeline Outages Must Also Fail Secure

If the collector goes offline while the database keeps committing role grants and export commands, the system cannot claim complete auditing if it relies on fire-and-forget calls.

### 26.1. Options

- Transactional outbox for critical mutations.
- Durable local queues/buffers with explicit limits where appropriate.
- Hold high-risk actions if mandatory evidence guarantees cannot be met.
- Allow low-risk actions in degraded mode with alerts.
- Reconcile source state against the audit store.
- Detect silent producers, outbox backlogs, and ingestion lag.

### 26.2. Do Not Turn Logging into a Weakness

Never fall back to world-readable files, public object storage, or raw secret logging to work around collector errors. If the audit pipeline adds latency, decouple via outbox+relay rather than dropping critical audits.

### 26.3. Evidence to Collect

Measure committed transactions, outbox records, delivered events, dedup counts, events missing past ingestion deadlines, and retries; never rely solely on seeing some events on a dashboard.

## 27. Observability, Metrics, and Health in Recovery

| Signal | Meaning |
|---|---|
| `report_commands_accepted_total` | Commands committed per contract |
| `report_jobs_completed_total` | Authoritative final completions |
| `report_jobs_unknown_total` | Outcomes needing reconciliation |
| `outbox_pending_age_seconds` | Event relay lag |
| `audit_reconciliation_gaps_total` | Missing or mismatched events |
| `queue_redeliveries_total` | Retries/duplicates |
| `orphan_report_objects_total` | Files lacking managing commands |
| `unauthorized_download_attempts_total` | Out-of-scope accesses |
| `key_decrypt_failures_total` | Backups/data failing decryption |
| `restore_verification_failures_total` | Post-restore checks failing |
| `role_version_mismatch_total` | Permission drift post-recovery |
| `provider_unknown_outcomes_total` | Ambiguous partner side effects |
| `RTO_observed_seconds` | Measured recovery duration |
| `RPO_observed_seconds` | Actual data lag vs. target |
| `security_readiness_by_feature` | Which features may safely reopen |
| `cross_tenant_denials_total` | Out-of-scope access attempts |

### 27.1. Never Put Sensitive Data into Labels

Avoid metric labels holding emails, tokens, raw user/resource IDs, object keys, or query strings. Use bounded labels like service, operation, outcome, environment, and error category. Keep correlation details in access-controlled audits/logs.

### 27.2. Distinguish Process Alive from Security Ready

Post-restore, a container may pass liveness checks while policies remain unreconciled or KMS keys unavailable. Health/readiness checks must reflect capability and protective preconditions rather than one blanket green flag.

## 28. Runbook 1 — Recovering Command DB After Failover

~~~text
RUNBOOK: COMMAND_DB_FAILOVER

1. Declare incident and freeze unsafe state-changing actions.
2. Verify incident scope, affected tenants and service versions.
3. Confirm identity, policy and credential trust roots.
4. Select authoritative database recovery point.
5. Restore or fail over using approved operator identity.
6. Validate integrity and schema/transaction log position.
7. Reconcile role/policy changes after recovery point.
8. Reconcile command state, outbox sequence and consumer offsets.
9. Resolve unknown outcomes; do not replay blindly.
10. Check orphan objects and outstanding download capabilities.
11. Verify audit capture, outbox delivery and gap alerts.
12. Run positive and negative tenant/permission probes.
13. Re-enable write and export traffic gradually.
14. Record observed RTO/RPO, residual gaps and cleanup evidence.
~~~

### 28.1. Do Not Drop Events Committed Prior to Timeout

If a client loses its response after DB commit, a retried request might create a duplicate command. Recovery must query commands by stable idempotency keys or business references before retrying.

### 28.2. Scope Operator Privileges

Never restore using a service account permitted to delete audits or all backups. Separate recovery privileges with expirations, approvals, audit events, and post-incident revocation per policy.

## 29. Runbook 2 — KMS Unable to Decrypt Backups

~~~text
RUNBOOK: KMS_DECRYPT_UNAVAILABLE

1. Verify key reference, version, environment and encryption context.
2. Confirm whether failure is outage, permission denial or key revocation.
3. Do not attempt plaintext fallback or unverified key import.
4. Hold restores requiring unavailable cryptographic guarantees.
5. Escalate to designated KMS/key recovery owner.
6. Verify workload identity, key policy and approved recovery route.
7. Test decrypt on synthetic fixture matching backup metadata.
8. Restore into isolated recovery environment using approved keys.
9. Validate integrity, tenant scope, role and audit state.
10. Reconcile key rotation and historical decrypt requirements.
11. Log operations without key material and close temporary access.
12. Reopen dependent features only after security verification.
~~~

### 29.1. Key Version Lifecycle

A system may need historical key versions to decrypt old data while encrypting new data under the current key. Never delete old keys before verifying rewrapping/re-encryption and restorability; equally, never retain compromised keys indefinitely out of convenience.

## 30. Runbook 3 — Audit Collector Offline

~~~text
RUNBOOK: AUDIT_COLLECTOR_OFFLINE

1. Verify collector failure and producer/outbox state.
2. Determine critical actions requiring durable audit.
3. Continue only actions whose required evidence stays durable.
4. Hold risk-heavy actions if audit guarantee cannot be met.
5. Avoid raw-log/PII/admin-secret fallback.
6. Monitor outbox backlog, storage quota and retry budget.
7. Restore collector credentials and connectivity with least privilege.
8. Drain backlog idempotently using stable event IDs.
9. Reconcile committed commands against completed audit events.
10. Investigate missing/mismatched events after allowed lag.
11. Confirm detection rules and alert routing using synthetic signal.
12. Remove temporary access and archive incident evidence securely.
~~~

### 30.1. Outage Ending Does Not Equal Resolved Data Loss

A healthy collector does not prove backlogs drained, duplicates were handled, or outage-era events exist. Reconcile state directly against authoritative sources.

## 31. Runbook 4 — Worker Crash and Queue Replay

~~~text
RUNBOOK: WORKER_CRASH_DURING_EXPORT

1. Pause uncontrolled redelivery for affected test command scope.
2. Identify authoritative command ID and last durable job state.
3. List objects created by the command, verify tenant and ACL.
4. Verify current authorization/revocation semantics for initiator.
5. Check attempts, leases, fencing tokens and idempotency records.
6. Reconcile partial objects, manifests and KMS encryption metadata.
7. Select safe resume/retry/cancel according to domain contract.
8. Resume one logical execution under scoped workload identity.
9. Confirm final object and job state; do not emit false completed.
10. Reconcile audit attempts, final outcome and notification status.
11. Cleanup temporary/orphan objects under retention policy.
12. Check negative download access and release held traffic.
~~~

### 31.1. Multi-Worker Fencing

If Worker A loses its lease and Worker B takes over, A might wake up and attempt to commit. For high-risk operations, target stores—not just in-memory locks—must validate versions/fencing tokens.

## 32. Hands-On Step 10 — Build a Fault-Injection Matrix

| Test ID | Fault | Expected secure outcome | Oracle |
|---|---|---|---|
| FT-01 | AuthZ timeout | Zero unauthorized reports created | DB/outbox/object |
| FT-02 | DB commit failure | Zero fake accepted/committed states | Transaction record |
| FT-03 | Post-commit timeout | Client retry creates no extra logical command | Idempotency store |
| FT-04 | Outbox relay crash post-send | Duplicate events handled cleanly | Event ID/audit store |
| FT-05 | Queue redelivery | Zero duplicate files/links/emails | Job, storage, provider |
| FT-06 | Worker crash post-upload | Orphans properly managed | Object/job reconciliation |
| FT-07 | Policy revoked while job queued | No out-of-contract execution | AuthZ, DB, artifact |
| FT-08 | KMS Encrypt outage | Zero plaintext reports | Storage inspection |
| FT-09 | KMS Decrypt outage during restore | Data unopenable without key | Restore state |
| FT-10 | Audit collector offline | Durable event / gap alert | Outbox/audit reconciliation |
| FT-11 | Restore pre-revocation snapshot | Revoked privileges never return | Role version/probe |
| FT-12 | Old event replayed post-revocation | Privileges never re-enabled | CAS/version state |
| FT-13 | Signed URL used past expiry | Unreadable per contract | Download negative call |
| FT-14 | Provider ACK lost | No out-of-contract duplicate emails | Provider sandbox |
| FT-15 | Stale credential post-rotation | Never widens or opens privileges | IAM/DB access test |
| FT-16 | Region failover stale cache | Tenant/policy isolation preserved | E2E response checks |
| FT-17 | New event → old consumer | Never defaults to wildcard scope | Compatibility tests |
| FT-18 | DB/queue overload | AuthZ and auditing stay enabled | Load/fault monitoring |
| FT-19 | Raw secret marker in exception | Never leaks in responses/traces | Sink scan |
| FT-20 | Backup corruption | Restore blocked and alerted | Integrity check |

### 32.1. Standardizing Outcomes

- **PASS:** fault genuinely triggered, oracles sufficient, and invariants upheld.
- **FAIL:** evidence shows an invariant violation.
- **BLOCKED:** unable to inject fault or lacking permission to inspect essential sources.
- **PARTIAL:** only part of the flow proven.
- **UNKNOWN:** final outcome undetermined within the observation window.

A test skipped because staging was down is not PASS. An HTTP 503 does not prove no unauthorized file was written.

## 33. Hands-On Step 11 — Structured Test Case

~~~yaml
test_id: FT-11
title: "Restore does not re-enable revoked role"
scope: "staging-isolated-recovery"
principals:
  admin_A: "synthetic-admin-A"
  viewer_A: "synthetic-viewer-A"
tenants:
  primary: "tenant-A"
  isolation_check: "tenant-B"
precondition:
  admin_has_export_role: true
  report_api_uses_authoritative_policy: true
sequence:
  - "create-consistent-snapshot"
  - "revoke-export-role-and-confirm-version-increment"
  - "inject-database-failure"
  - "restore-snapshot-to-isolated-environment"
  - "reconcile-policy-and-revocation-after-recovery-point"
  - "replay-pending-export-commands-under-defined-policy"
expected:
  revoked_role_does_not_reappear: true
  unauthorized_export_does_not_commit: true
  no_cross_tenant_report_object: true
  audit_records_restore_and_denial: true
  security_readiness_before_reopen: true
evidence:
  - "role-and-policy-versions"
  - "command-db-and-outbox-state"
  - "object-storage-negative-probe"
  - "audit-reconciliation"
  - "release-gate-record"
cleanup:
  - "remove-synthetic-objects-and-roles"
  - "stop-isolated-recovery-resources"
  - "verify-no-expired-test-credentials-remain"
~~~

This is a test specification, not executable syntax for a specific runner. Implementation requires defining snapshot capture mechanisms, fault triggers, authoritative policy sources, deadlines, and cleanup rules.

## 34. Hands-On Step 12 — E2E Test with Audit Collector Offline

### 34.1. Preconditions

- Synthetic Admin A account authorized to create report A.
- Command DB and audit outbox share an appropriate transaction.
- Collector can be faulted without impacting live systems.
- Query access to authoritative DB/outbox, audit store, and object storage.
- Test run ID to correlate evidence.

### 34.2. Steps

1. Sever the path to Collector within test scope.
2. Have Admin A create a permitted report.
3. Verify API returns accepted **only after command DB commits**.
4. Verify outbox holds the unsent event with a stable event ID.
5. Allow Worker to build the private file if policy permits during collector outages.
6. Verify zero files contain out-of-tenant data or forbidden fields.
7. Restore Collector; let relay retry within budget and deduplicate.
8. Reconcile accepted/completed events against command/job/object authority.
9. Verify audit gap alerts or backlog signals fired during the outage.
10. Clean up test files, commands, and permissions.

### 34.3. Pass Condition

Committed actions leave durable events or wait per policy; post-recovery, matching events ingest and reconcile with zero false completions and no duplicate logical actions from retries. Seeing Collector return HTTP 200 after recovery is insufficient on its own.

## 35. Hands-On Step 13 — E2E Restore and Replay Test

### 35.1. Test Scenario

Create a permitted command and crash Worker after creating the object; simultaneously, an older snapshot omits completion state. Post-restore, the queue still delivers a redelivered message.

### 35.2. Oracles

| Source | What to verify |
|---|---|
| Command store | Single logical command, valid state and version |
| Idempotency record | Retries do not multiply effects |
| Object storage | File belongs to exact tenant, private, encrypted |
| Download gateway | Zero out-of-contract grants/links |
| Queue/DLQ | Expired messages are not processed improperly |
| Audit store | Accurate attempt and final outcome |
| Key/IAM | KMS and workload access properly scoped |
| Cleanup process | Orphan objects managed |

### 35.3. Edge Cases

If an object uploaded yet the job DB never committed, recovery must not mark completed solely from object name. Verify manifest, ownership, encryption, file contents, and policy version. Conversely, never delete unfamiliar objects automatically if legal holds or separate lifecycle policies apply.

## 36. Hands-On Step 14 — Reconciling Actual Observed RTO/RPO

Collect a drill timeline table:

| Milestone | Illustrative timestamp |
|---|---|
| Fault begins | 10:00 |
| Detection alert | 10:02 |
| Containment | 10:05 |
| Recovery point selected | Snapshot 09:55 |
| Database restore finished | 10:21 |
| Replay/reconciliation finished | 10:27 |
| Security negative tests PASS | 10:34 |
| Controlled canary PASS | 10:38 |
| Traffic reopened | 10:40 |

With these illustrative numbers, time to reopen from fault is 40 minutes; **never conclude RPO equals 5 minutes** without knowing how many post-09:55 changes were replayed/reconciled. RPO measures actual data loss relative to target, not merely snapshot interval.

### 36.1. Separate Detection, Technical Restore, and Business Recovery

When the DB accepts queries at 10:21, the system is still not safely recovered until 10:40 because permissions must be reconciled and negative access probed. RTO measures **verified capability**, not pod restart time.

### 36.2. Record Deviations from Targets

If observed RTO exceeds target, log root causes, action owners, and remediation deadlines. Never massage timestamps to look better. A strong exercise reports **targets, observations, limitations, and residual risks** honestly.

## 37. Hands-On Step 15 — Protecting the Recovery Control Plane

Recovery operators hold high privileges; that plane is its own attack surface.

### 37.1. Proposed Privilege Model

| Role | Needed permissions | Excluded by default |
|---|---|---|
| Incident Commander | Authorize recovery steps/phases, coordinate | Read raw DB/secrets across all tenants |
| Database Restore Operator | Restore approved backups into exact environment | Delete audit store |
| Key Recovery Operator | Execute procedural KMS/key recovery | Arbitrarily edit business roles |
| Audit Investigator | Query scoped evidence | Edit/delete audit events |
| Application Release Owner | Deploy/canary/rollback approved images | Bypass IAM and policies |
| Data Owner | Approve data retention/purpose | Edit arbitrary production IAM |
| Security Reviewer | Verify invariants, approve | Access unneeded raw secrets |

### 37.2. Break-Glass Requires Evidence

When emergency access is needed, record approver, ticket/reason, TTL, resource scope, two-person approval where policy mandates, independent auditing, and automated revocation. Never keep an untraceable shared root password "because recovery is special."

### 37.3. Test Privilege Boundaries

Verify operator roles cannot read out-of-scope tables, delete audits, or alter unrelated key policies. Clean IAM policy tables are insufficient; test effective permissions on target resources.

## 38. Hands-On Step 16 — Rolling Releases and Rollbacks

Recovery involves code versions as well as data.

### 38.1. Mixed-Version Risk

Report API v3 adds `allowed_field_groups` to commands. Worker v2 does not recognize that field and defaults to exporting all fields. Rolling back to Worker v2 for an availability bug can cause a worse leak than the original incident.

### 38.2. Compatibility Matrix

| Producer | Consumer | Security contract test |
|---|---|---|
| API v2 | Worker v2 | Baseline |
| API v2 | Worker v3 | Legacy events still bounded in scope |
| API v3 | Worker v3 | New field limits enforced |
| API v3 | Worker v2 | Unknown field never defaults to allow |
| Old replayed queue event | New worker | Provenance and reauthorization |
| Old downloader | New report object | Does not open access |
| Old policy cache | New role version | Revocations never lost |
| Restored DB | New service image | Schema and policies compatible |

### 38.3. When Rollback Is Unsafe

You may need to pause exports, isolate consumers, hold the queue, and fix-forward rather than reverting to a vulnerable image. Base decisions on **security invariants**, not deployment health alone.

## 39. Hands-On Step 17 — CI/CD Gates and Release Evidence

A sound pipeline might look like:

~~~mermaid
flowchart TD
    A[Inventory + invariants reviewed] --> B[Static/IAM/security contract checks]
    B --> C[Unit + integration negative tests]
    C --> D[Outbox/replay and audit reconciliation tests]
    D --> E[Isolated backup restore drill]
    E --> F[Fault injection + E2E probes]
    F --> G{Critical invariants proven?}
    G -->|No / blocked| H[Block release + assign owner]
    G -->|Yes| I[Scoped canary]
    I --> J[Observe audit, policy and recovery signals]
    J --> K{Safe to promote?}
    K -->|No| L[Contain / rollback / fix-forward]
    K -->|Yes| M[Promote with evidence]
~~~

### 39.1. Release Evidence Bundle

Each significant release should link artifact digests, config/policy/schema versions, commit refs, test run IDs, PASS/FAIL/BLOCKED statuses, fault scopes, observed RTO/RPO, audit gap results, authors/approvers, and residual risks.

### 39.2. Keep Secrets Out of Evidence

Screenshots showing raw tokens, DB connection strings, or real CSVs do not belong in dossiers. Use references, synthetic markers, redacted metadata, and need-to-know access controls.

### 39.3. Do Not Promote on Unknown Critical Guarantees

If a critical KMS-fault test or object-store check could not run, mark BLOCKED/PARTIAL and apply the authoritative release policy. Never infer PASS from mocked unit tests or healthy test deploys.

## 40. Architectural Trade-Off Evaluation

| Choice | Benefit | Risk/cost | When to consider |
|---|---|---|---|
| Inline synchronous audit collector | Clear delivery status | Latency/outage coupling | Special actions needing synchronous ACK per contract |
| Transactional outbox | Durable commit/event linkage | Relay, schema, and duplicates | Critical mutations in same DB |
| CDC | Captures direct DB changes | Lacks actor/policy semantics | Reconciliation and detection |
| Append-only audit storage | Resists post-write alteration | Cost, governance | High-integrity events |
| Cross-region backups | Higher resilience | Key/region policies, replication lag | Risk-aligned DR |
| Point-in-time restore | Granular recovery points | Log retention/consistency | Data needing exact recovery |
| Queue replay | Recovers unfinished work | Duplicates/stale permissions | When paired with idempotency & reauthorization |
| Signed URLs | Efficient downloads | Hard to revoke / forwardable | TTL/scope matched to data sensitivity |
| Download gateway | AuthZ on every download | Availability/latency | Sensitive data needing fast revocation |
| Separate recovery identities | Smaller blast radius | Operational complexity | High-privilege systems |
| Full stop on audit outage | Preserves strict guarantees | Availability loss | Only critical actions needing mandatory proof |
| Bounded degraded mode | Keeps unrelated functions alive | Requires detailed policies | Once security invariants are proven |

No option is automatically safe by name. Every choice requires owner-approved assumptions, evidence, and residual risks.

## 41. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Log completed pre-commit | False audits | Commit-aware events |
| Use HTTP 200 as audit proof | Unproven business effects | State/object oracles |
| Fire-and-forget critical audits | Events lost on crash | Durable outbox/buffers |
| Hash chain = audit completeness | Misses unemitted events | Reconciliation |
| Every event actor = system | Cannot trace users | Separate initiator/executor |
| Backup success = restore success | Data/keys untested | Isolated restore drills |
| Reopen traffic immediately post-restore | Old roles/policies resurface | Security readiness gates |
| Replay entire queue unchecked | Duplicates and stale permissions | Authority/idempotency |
| Last event wins | Revocations overwritten | Monotonic versions/CAS |
| App can delete audit store | Easy evidence erasure | Segregated permissions |
| Restore with hardcoded root password | Huge blast radius | JIT scoped recovery identity |
| KMS down → plaintext backups | Data leakage | HOLD, key recovery |
| Worker crash → blindly resend | Duplicate files/emails | Reconciliation, stable commands |
| Signed URL outlives revocation | Unauthorized downloads | TTL/revocation/download gates |
| Lost callback → assume failed | Duplicates or false audits | UNKNOWN + provider reconciliation |
| Image-only rollback | Policy/key/data mismatch | Mixed-version security tests |
| Run drills on production data | Real data leaks | Synthetic fixtures |
| Liveness 200 = recovered | Guards may be broken | Negative probes |
| Skipped test = PASS | Unproven decisions | BLOCKED/PARTIAL |
| Metric labels contain PII/secrets | Privacy and high cardinality | Bounded labels/redaction |
| Forget test file/role cleanup | Residual access/PII | Verified cleanup |
| RTO measured to DB online | Reopened while permissions wrong | RTO to security-approved capability |

## 42. Project Acceptance Checklist

### 42.1. Analysis

- [ ] Asset inventory, data classes, owners, and purposes exist.
- [ ] Diagrams cover sync/async, storage, queues, audits, backups, and control plane.
- [ ] Trust boundaries, security assumptions, and failure modes listed.
- [ ] Invariants have IDs, owners, evidence, and test oracles.
- [ ] Tenant isolation, role delegation, and field-level scopes addressed.

### 42.2. Audit

- [ ] Event catalog separates requested, accepted, committed, denied, failed, unknown.
- [ ] Schema includes verified initiator, executor, resource, tenant, and policy.
- [ ] Critical committed events use durable capture.
- [ ] Retries/duplicates/out-of-order events controlled.
- [ ] Append/read/delete permissions separated.
- [ ] Zero raw secrets or excess PII logged.
- [ ] Transaction-to-audit reconciliation and gap alerts exist.

### 42.3. Recovery

- [ ] Recovery types, RTO/RPO, and owners approved.
- [ ] Backups enforce retention, encryption, integrity, and restore tests.
- [ ] Snapshot/queue/outbox checkpoints correlated.
- [ ] Restores reconcile policy/role/tenant changes.
- [ ] KMS/key versions and bootstrap identities recoverable.
- [ ] Worker replays enforce reauthorization and idempotency.
- [ ] Orphan objects, links, and notifications handled.
- [ ] Break-glass uses approvals, TTLs, audits, and revocations.
- [ ] Traffic reopens only after negative security probes pass.

### 42.4. Verification

- [ ] Unit, integration, contract, and E2E negative tests exist.
- [ ] Fault injection covers Policy, DB, Queue, KMS, Storage, and Audit.
- [ ] Observation windows suit async retries.
- [ ] Positive controls prevent false negative-test PASSes.
- [ ] Rollbacks/mixed versions tested.
- [ ] Observed RTO/RPO and limitations recorded.
- [ ] PASS/FAIL/BLOCKED/PARTIAL/UNKNOWN cleanly separated.
- [ ] Evidence contains no production secrets.
- [ ] Cleanup verified.
- [ ] Residual risks have owners and authoritative sign-offs.

## 43. Extension Exercise A — Audit Design for Role Changes

A support agent uses a temporary 30-minute grant to modify a learner's role; the change commits while the Audit Collector is offline.

**Task:** define event types, schema fields, commit boundary, and reconciliation.

**Hint:** support agent is initiator, service is executor, user is subject; include ticket/delegation grant, before/after roles, tenant, policy decision, and transaction ref. Committed events persist durably or actions hold per policy; never record `actor=system` or confuse event emission with commit.

## 44. Extension Exercise B — Restoring the Audit Store Independently

The business DB is intact, yet the Audit Store lost one hour of data due to a retention misconfiguration. The outbox already marked records delivered during that hour.

**Task:** propose recovery sources and limitations.

**Hint:** check outbox retention, archived event transports, transaction logs/change history, and business authorities. Never claim lost `DENY` decisions can be fully reconstructed if they existed solely in the lost log. Document unrecoverable gaps, affected scope, and incident procedures.

## 45. Extension Exercise C — Lost KMS Key After Rotation

Backups use key version N, while live systems moved to N+1. An operator disabled N, breaking restores.

**Task:** build a key-recovery/re-encryption plan and security conditions.

**Hint:** historical decrypt policies, avoiding opening full key policies as a shortcut, authorized key recovery, rewrapping/re-encryption, and restore drills. Measure real RTO instead of assuming key existence suffices.

## 46. Extension Exercise D — Queue Replay After Data Deletion

An old DLQ event commands exporting a learner whose data was deleted/restricted per policy. Post-DR, an operator replays all events to clear the backlog.

**Task:** identify the risk and design guards.

**Hint:** data lifecycle/revocation state must be authoritative; never process stale events using stale snapshots, and never allow "DLQ replay" to bypass current policies. Test output files, caches, and audits; hold indeterminate commands.

## 47. Extension Exercise E — Standby Region Failover

Region B's DB replica and secret policies lag Region A by 20 minutes. An admin role is revoked 5 minutes before Region A fails. Traffic fails over to B.

**Task:** design security readiness and permission versioning.

**Hint:** role/policy epochs, replication budgets, holding high-risk operations absent authoritative changes, and post-failover negative access probes. Never trade away security by accepting stale roles for availability.

## 48. Extension Exercise F — Proving Actual RPO

Snapshots run every 10 minutes. Post-incident, the team reports RPO=10 minutes, yet an external queue event processed outside the DB cannot be reconciled.

**Task:** explain why the report is incomplete.

**Hint:** RPO must account for logical state and side effects, not merely snapshot intervals. Outcomes may be lost, duplicated, or ambiguous; require audit/command/object/provider evidence and per-stream RPO definitions.

## 49. Extension Exercise G — Auditing Becomes a Leak Channel

A team turns on debug logging to troubleshoot failed exports; middleware prints raw JWTs and entire reports into a SaaS tracing platform.

**Task:** design secure telemetry preserving debuggability.

**Hint:** structured allowlists, correlation IDs, scoped actor/resource refs, secret-marker tests, query RBAC, retention, and vendor data-flow reviews. Never rely on trace sampling to stop leaks; logging 1% still leaks 1%.

## 50. Design Grading Rubric

| Criterion | 0 — Missing | 1 — Partial | 2 — Evidenced |
|---|---|---|---|
| Assets/trust boundaries | None | Generic diagram | Clear scope/data flows/owners |
| Security invariants | Vague prose | Some assertions | IDs and concrete oracles |
| Audit catalog/schema | Free-form logs | Events exist, outcomes vague | Semantics, actors, commit refs |
| Durable auditing | Fire-and-forget | Retries yet blind gaps | Outbox/buffer + reconciliation |
| Tenant & role integrity | UI checks only | API-level guards | E2E, restore/replay negative tests |
| Backup plan | "Daily backups" only | Restore steps exist | Isolated restores, keys, RPO |
| Recovery sequencing | Restart everything | Dependency steps listed | Security readiness + probes |
| Async recovery | Replay all | Local dedup only | Authority + idempotency + fencing |
| Audit integrity/privacy | Logs everything | Partial RBAC/redaction | Access/retention/gap testing |
| Failure testing | Happy path | Single mocks | Realistic faults + downstream oracles |
| Release/rollback | Image-only rollback | Compatibility tests exist | Mixed-version security evidence |
| Incidents/runbooks | Generic text | Checklists | Owners, stops, cleanup, evidence |
| RTO/RPO | None | Theoretical targets | Observed metrics and gap reports |
| Trade-offs/residual risks | Omitted | Trade-offs listed | Clear owners/decisions/mitigations |

Total scores only guide reviews. **Never use high overall scores to excuse critical flaws** like cross-tenant exports, fallback admin rights, or restores resurrecting revoked roles. A single critical invariant FAIL blocks release under the corresponding gate.

## 51. Sample Project Handoff Dossier

~~~yaml
project: "secure-audit-recovery-hands-on"
environment: "isolated-staging"
scope:
  critical_flows:
    - "role-change"
    - "report-export"
    - "download"
  tenants:
    - "synthetic-tenant-A"
    - "synthetic-tenant-B"
artifacts:
  - "asset-and-trust-boundary-map"
  - "security-invariants-register"
  - "audit-event-catalog-and-schema"
  - "transaction-outbox-design"
  - "reconciliation-design"
  - "backup-restore-and-replay-plan"
  - "recovery-runbooks"
  - "test-matrix-and-evidence"
  - "risk-and-decision-log"
verification:
  critical_tests:
    - "cross-tenant-denial"
    - "audit-commit-reconciliation"
    - "worker-crash-idempotency"
    - "restore-revoked-role-negative"
    - "kms-encryption-failure"
    - "rollback-mixed-version"
  result: "PENDING_UNTIL_VERIFIED"
  blockers: []
  observed_rto: "to-be-measured"
  observed_rpo: "to-be-measured"
governance:
  data_owner: "to-assign"
  security_reviewer: "to-assign"
  release_approver: "to-assign"
cleanup:
  synthetic_data_removed: "to-verify"
  temporary_credentials_revoked: "to-verify"
~~~

This is a template, not a claim that any project was executed. Honest handoff dossiers record PENDING, BLOCKED, UNKNOWN, and remaining risks rather than painting every box green.

## 52. Conclusion

**Designing audit and recovery** exercises system correctness under imperfect conditions. Auditing must explain **who did what, under which rights, on which resource, which outcomes actually committed, and which events might be missing**. Recovery must prove **data, permissions, keys, async jobs, and copies** return to a trustworthy state, rather than merely bringing processes back up.

From the multi-tenant online learning platform case study, key principles emerge:

- Design the **audit event catalog and commit semantics** before picking logging libraries.
- Use **durable event capture and reconciliation** to prevent evidence gaps when collectors or workers fail.
- Recover from **backups + change history + queue/object state + policy authority**, never database snapshots alone.
- Preserve **least privilege, tenant isolation, encryption, and revocations** across restarts, restores, replays, rollbacks, and emergency access.
- Distinguish **target RTO/RPO** from drill measurements, and process health from **security readiness**.
- Verify via **negative E2E tests and downstream oracles**, never HTTP responses, pretty logs, or green dashboards alone.
- Disclose explicitly what is **irreversible** and which residual risks need owner sign-off.

A passing design must answer: **"When the system suffers a serious failure, how do we know which evidence is accurate, from which point to recover, how to resolve in-flight tasks, whether revoked rights can resurface, and which checks authorize reopening service?"** Answering with diagrams, contracts, runbooks, and drill results is the core objective of this hands-on project.
