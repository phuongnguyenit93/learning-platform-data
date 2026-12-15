# Hands-on Project: Adding Auditing and Monitoring for the IAM Identity Lifecycle

## 1. Project Objectives

A **Joiner–Mover–Leaver (JML)** flow may create, update, or disable accounts while operations teams still do not know **who requested it**, **which policy applied**, **which application has not synced**, or **whether old permissions still work**. This hands-on project walks through adding an **audit trail** and **monitoring** (operational and security observability) so discrepancies are never hidden across systems.

Scope belongs to module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**, focusing on verification–account creation–entitlement assignment–review–revocation upon role change, connecting HRIS, IAM orchestrator, Identity Provider (IdP), SSO, SCIM, RBAC/ABAC, service accounts, and target applications. Outcomes must reduce **residual access** and support full-lifecycle auditability.

Learners must deliver:

1. A unified audit event design covering Joiner, Mover, Leaver, approvals, policy decisions, and provisioning.
2. Event correlation using correlation ID, event ID, actor, subject, and target.
3. Dashboards tracking grant/revocation latency, state drift, connector failures, and security events.
4. Alerts with thresholds, priority tiers, owners, remediation guides, and noise reduction.
5. Reconciliation procedures, audit testing, failure simulations, and drill reports.

**Safety boundaries:** use only dummy accounts, systems, and data in a sandbox. Never write passwords, OTPs, access/refresh tokens, API keys, private keys, or sensitive payloads into logs; audit records must enable investigation without becoming a secret store.

## 2. Context and Assumptions

The simulated organization has an HRIS as its personnel status source, IAM orchestrating events, IdP/SSO providing authentication, CRM supporting SCIM, a Finance app using a proprietary API, and a CI/CD bot with a service principal. Assumed policies: Sales VN may read VN CRM, Finance may read Finance reports, Leavers retain zero interactive access; administrators require separate approval.

Three sample events:

~~~yaml
events:
  - eventId: "join-201-v1"
    version: 1
    personId: "test-person-201"
    type: JOINER
    department: SALES
    region: VN
    effectiveAt: "2026-12-02T09:00:00+07:00"
  - eventId: "move-202-v4"
    version: 4
    personId: "test-person-202"
    type: MOVER
    fromDepartment: SALES
    toDepartment: FINANCE
    effectiveAt: "2026-12-03T09:00:00+07:00"
  - eventId: "leave-203-v9"
    version: 9
    personId: "test-person-203"
    type: LEAVER
    effectiveAt: "2026-12-04T18:00:00+07:00"
~~~

This is illustrative data, not a real HRIS schema. All thresholds in this lab must be derived from test-environment policies and SLAs; never use dummy figures to claim real compliance levels.

## 3. Distinguishing Audits, Logs, Metrics, Traces, and Alerts

| Component | Question Answered | Example |
|---|---|---|
| **Audit event** | Who/what performed a significant change, and on what basis? | Approver approved Finance role for `person-202` |
| **Operational log** | What is a component currently processing, and what error occurred? | SCIM connector returned HTTP 429 |
| **Metric** | How well is the system performing over time? | 95th percentile revocation latency |
| **Trace** | Which services and connectors did a workflow traverse? | HRIS → IAM → IdP → CRM |
| **Alert** | Who must act immediately when a risky condition arises? | Leaver still accesses CRM past SLA |

Audit records must be trustworthy, protected from unauthorized modification, and governed by retention and read-access policies. Operational logs may hold short-term diagnostics but are not automatically sufficient as authorization decision evidence. Aggregated metrics track trends but cannot replace detailed records when investigating individual identities.

## 4. Standardized Audit Event Design

Each audit event should include:

| Group | Illustrative Fields | Meaning |
|---|---|---|
| Identifiers | `eventId`, `correlationId`, `causationId` | Distinguish one action from the end-to-end workflow chain |
| Timestamps | `occurredAt`, `observedAt`, `effectiveAt` | Distinguish when business event happened vs. when system observed it |
| Principals | `actorId`, `actorType`, `subjectId` | Executing person/system and affected identity |
| Source/target | `sourceSystem`, `targetSystem`, `tenantId` | Establish integration boundaries |
| Action | `action`, `lifecycleType`, `operation` | E.g., `GRANT`, `REVOKE`, `ACCOUNT_DISABLE` |
| Basis | `policyId`, `policyVersion`, `approvalId` | Explain the decision |
| Outcome | `status`, `reasonCode`, `retryCount` | `SUCCESS`, `FAILED`, `PENDING` and root cause |
| Reconciliation | `desiredStateHash`, `observedStateHash` | Detect state drift without logging sensitive payloads |

Example audit JSON:

~~~json
{
  "eventId": "audit-000045",
  "correlationId": "corr-move-202-v4",
  "causationId": "move-202-v4",
  "occurredAt": "2026-12-03T02:00:04Z",
  "actorId": "iam-orchestrator",
  "actorType": "SERVICE",
  "subjectId": "test-person-202",
  "sourceSystem": "IAM",
  "targetSystem": "CRM",
  "lifecycleType": "MOVER",
  "action": "ENTITLEMENT_REVOKE",
  "entitlement": "crm.customer.read.vn",
  "policyId": "jml-access-policy",
  "policyVersion": "12",
  "approvalId": "approved-move-202",
  "status": "SUCCEEDED",
  "reasonCode": "ROLE_CHANGED",
  "retryCount": 0
}
~~~

Do not log full HR profiles, unnecessary emails, customer records, or token values. When querying an identity is needed, use pseudonymous IDs or protected references; when hashing, ensure low-entropy data is not inadvertently exposed.

**Event ID** identifies the audit record, **causation ID** links the input event that triggered the action, and **correlation ID** ties the entire chain together. If a consumer receives a duplicate event, multiple retry logs may appear, but it must never misrecord that multiple new entitlements were granted.

## 5. Audit Emission Map in the JML Flow

~~~mermaid
flowchart TD
    H[HRIS event] --> I[IAM workflow]
    I --> P[Policy RBAC / ABAC]
    P --> A[Approval / SoD]
    A --> D[IdP / SSO]
    D --> S[SCIM / Application]
    S --> R[Readback / Reconciliation]
    H --> L[Audit collector]
    I --> L
    P --> L
    A --> L
    D --> L
    S --> L
    R --> L
    L --> M[Metrics / Traces]
    M --> N[Dashboard / Alerts]
~~~

Define minimum checkpoints:

1. **Event received/validated:** source, identifier, version, `effectiveAt`, valid or rejected.
2. **Policy evaluated:** policy version, normalized role/ABAC attributes, allow/deny outcome.
3. **Approval recorded:** approver, scope, expiry, and SoD decision.
4. **Provisioning attempted:** target, operation, correlation ID, request status; never log connector tokens.
5. **Provisioning observed:** readback of account, groups, target permissions, and verification timestamp.
6. **Authorization enforced:** ALLOW/DENY results of access checks or critical access events.
7. **Reconciliation completed:** permission drift, remediation, accountable owner, and closure state.

An audit record at "SCIM command succeeded" does not replace an audit record for "permissions at target are correct." For Leavers, distinguish disabling the account at the IdP from terminating old SSO sessions or API keys.

## 6. Invariants to Monitor

An **invariant** is a condition the system must always maintain regardless of event ordering or network errors. Suggested invariants:

~~~text
INV-01: TERMINATED identity holds no interactive access beyond SLA.
INV-02: Recent MOVER retains no old role permissions outside policy/exceptions.
INV-03: Unverified/unapproved JOINER receives no sensitive permissions.
INV-04: Every privileged grant carries valid approval and expiry.
INV-05: Stale events never restore permissions revoked at a newer version.
INV-06: Every service principal has a verified owner and review deadline.
INV-07: REVOKE decisions are verified at the application, not solely in IAM.
~~~

Monitoring should compare **desired state** from HRIS/policy with **observed effective access** from the IdP and apps. A user might be removed from an IdP group yet still hold a direct CRM ACL; measuring only closed tickets will miss violations of INV-02/INV-07.

## 7. Building Metrics and Dashboards

| Metric | Definition | Significance |
|---|---|---|
| `provisioning_success_ratio` | Verified accurate targets / total due targets | Distinguishes command dispatch from convergence |
| `deprovisioning_latency` | Time from `effectiveAt` until access is blocked | Detects overdue Leavers |
| `access_reconciliation_gap` | Count of unapproved actual permissions | Measures residual access |
| `pending_connector_operations` | Operations in PENDING state per target | Bottlenecks or connectivity loss |
| `connector_error_ratio` | Connector errors / total calls by type | Detects SCIM/API outages |
| `stale_event_rejected_count` | Count of stale events properly rejected | Observes event ordering enforcement |
| `orphan_service_principals` | Machine identities lacking an owner | Risk of unmonitored residual secrets |
| `audit_event_gap_count` | Required checkpoints missing audit events | Controls evidence completeness |

Organize dashboards in three layers: **overall system health** (SLAs, errors, backlog), **security risk** (active Leavers, overdue privileged grants, overlapping rights), and **investigation details** (search by correlation ID, event ID, target). Avoid placing person IDs or emails as high-cardinality metric labels; high-cardinality metrics drive costs and leak data.

Example formulas:

~~~text
revokeLatency = firstObservedDeniedAt - effectiveAt
overdueRevocations = count(revokeLatency > approvedRevocationSLA)
unexpectedGrants = actualEffectiveGrants - approvedDesiredGrants
auditCompleteness = checkpointsWithAudit / expectedCheckpoints
~~~

Measurements must avoid miscounting before `effectiveAt` arrives or when only one app completes. Use consistent timestamps (prefer UTC in logs), track latency per target, and record unknown status when telemetry is missing.

## 8. Designing Alerts and Response Workflows

| Alert | Trigger Condition | Suggested Priority | Responder |
|---|---|---|---|
| Leaver still active | Interactive access persists past approved deadline | Critical | Security + IAM On-call |
| Privileged grant expired | Sensitive entitlement active past expiry | High | IAM + App Owner |
| SCIM sync failure | Repeated target errors or backlog past SLA | High | IAM Operations |
| Missing audit trail | Critical workflow checkpoint missing | High | Security Engineering |
| Orphaned service identity | Service principal unowned past handling window | Medium/High by privilege | App Owner |
| Unexpected access grant | Actual grant missing from policy/approval | High/Critical by resource | Security |
| Out-of-order event regression | Stale event restores revoked access | Critical | IAM + Incident Team |

Priorities are illustrative; real environments must classify by system, data sensitivity, and SLA. Every alert needs an **owner**, playbook, link to evidence, open time, handling status, and closure criteria. Reduce alert fatigue via deduplication by correlation/target, incident grouping, reasonable duration thresholds, and approved maintenance windows. Never let noise suppression hide a real Leaver retaining access.

When a security invariant is violated, specify containment steps if policy allows—such as terminating risky sessions or locking the IdP account; changes outside sandbox must be performed by authorized personnel.

## 9. Java Audit Event Emission Example

This illustrates event emission structure from a Java application. The audit writer should support durability, retries, and designed delivery guarantees; this snippet does not replace production audit infrastructure.

~~~java
import java.time.Instant;
import java.util.Map;

record AuditEvent(
    String eventId,
    String correlationId,
    String actorId,
    String subjectId,
    String action,
    String targetSystem,
    String result,
    Instant occurredAt
) {}

interface AuditPublisher {
    void publish(AuditEvent event);
}

class LifecycleService {
    private final AuditPublisher audit;

    LifecycleService(AuditPublisher audit) {
        this.audit = audit;
    }

    void recordRevocation(
        String eventId,
        String correlationId,
        String personId,
        String target,
        boolean verified
    ) {
        audit.publish(new AuditEvent(
            eventId,
            correlationId,
            "iam-orchestrator",
            personId,
            "ENTITLEMENT_REVOKE_VERIFIED",
            target,
            verified ? "SUCCEEDED" : "FAILED",
            Instant.now()
        ));
    }
}
~~~

To avoid losing audit records when business state commits but the publisher fails, consider a **transactional outbox** or equivalent durable write mechanism. When the audit pipeline is unavailable, fail-open vs. fail-closed business behavior must be determined by risk and policy. Never mark an audit event as emitted when it is only buffered in memory.

## 10. Testing Audit and Monitoring Data

| ID | Scenario | Expectation |
|---|---|---|
| AM01 | Successful Joiner | Source event, policy, approval, provisioning, and readback logged |
| AM02 | Joiner denied due to missing approval | DENY and reason logged, zero unintended grants |
| AM03 | Mover grants new access and strips old access | Before/after and targets traceable |
| AM04 | Valid Leaver | Evidence of login and target permission blocks |
| AM05 | SCIM times out after server applied change | Retry does not duplicate grants; audit stays consistent |
| AM06 | Replayed event | Not counted as multiple permission changes |
| AM07 | Stale Mover arrives after Leaver | Blocked and logged with reason `STALE_EVENT` |
| AM08 | App retains direct grant | Reconciliation surfaces discrepancy |
| AM09 | Audit collector fails | Does not report fake 100% coverage |
| AM10 | Leaver exceeds SLA alert | Alert routes to right owner with evidence |
| AM11 | Privileged grant expires | Alert and remediation per policy |
| AM12 | Service account lacks owner | Detected and finding created |
| AM13 | Log contains token/secret | Test fails and enforces redaction |
| AM14 | Service clock skew | Anomalous timestamps flagged without skewing SLA metrics |
| AM15 | Bulk event spike | Backpressure applied with log-loss controls |

Carefully distinguish **audit event sent** from **stored, searchable, and preserved**. Create tests for collector disconnection, duplicate retries, out-of-order arrivals, audit storage access controls, and unauthorized log tampering.

## 11. Automated Reconciliation and Residual Access Evidence

Design a scheduled or failure-triggered reconciliation job:

1. Fetch authoritative identities and JML state; record snapshot ID, version, and timestamp.
2. Compute approved entitlements from RBAC/ABAC, SoD, and active exceptions.
3. Enumerate accounts and effective grants across IdP, CRM, Finance, local ACLs, and service principals.
4. Check pagination and inventory freshness; missing data sources must appear as UNKNOWN, never assumed empty.
5. Diff actual vs. desired to identify excess rights, missing rights, orphan accounts, and missing owners.
6. Create findings with severity, owner, SLA, audit link, and remediation action.
7. Execute approved remediation; read back and run live API DENY/ALLOW tests afterward.
8. Close findings only once final state is verified.

For example, a Mover leaves Sales yet a local CRM role still permits export. IAM reports the IdP group was removed, but reconciliation catches the excess grant; after removal, re-test the export API with an old session to verify no access path remains past deadline.

## 12. Audit Protection and Privacy Design

Audit trails can contain identifiers, sensitive actions, and forensic data. Controls:

- **Least privilege:** only authorized audit, security, and ops roles have corresponding read permissions.
- **Integrity:** prevent unauthorized edits/deletes via append-only/immutability and appropriate integrity checks.
- **Retention:** retention periods compliant with legal, contractual, audit, and privacy policies.
- **Data minimization:** log only required fields; never dump secrets or full HR/customer payloads.
- **Time synchronization:** use UTC and synchronized clocks across systems to order events accurately.
- **Audit of audit access:** reads, exports, or config changes to audit storage must also be audited.
- **Incident handling:** alert on dropped logs, missing checkpoints, collection policy edits, or anomalous audit-store access.

Never promise "immutable logs" if administrators can freely alter the storage layer; in your submission, explicitly state the protections and limitations of the simulated system.

## 13. Step-by-Step Project Implementation Process

### Step 1 — Map JML Flows and Select Checkpoints

Diagram HRIS → IAM → IdP/SCIM → applications and list events requiring audits. For each checkpoint, define producer, consumer, mandatory fields, and failure behavior.

### Step 2 — Define Schema and Correlation

Standardize `eventId`, `causationId`, `correlationId`, `subjectId`, `actorId`, target, action, status, timestamp, and `policyVersion`. Document schema versioning and additive compatibility rules.

### Step 3 — Emit Audits, Metrics, and Traces

Instrument the chosen locations; ensure zero secrets are logged. Emit aggregated metrics by event type, connector, target, and status without using personal IDs as labels.

### Step 4 — Build Dashboards and Alerts

Create three views: operations, security, and investigation; configure alerts per approved SLAs with owners, runbooks, and closure conditions.

### Step 5 — Run Test Scenarios

Execute Joiner, Mover, Leaver, SCIM errors, duplicate events, stale events, residual local permissions, and collector disconnects. Confirm events/metrics/traces/alerts produce complete evidence.

### Step 6 — Reconcile and Sign Off

Compare desired state against effective app access; record findings, remediations, and readback outcomes. Base completion on target systems, not merely IAM workflow state.

## 14. Lab Grading Rubric

| Category | Max Points | Required Evidence |
|---|---:|---|
| JML flow diagram and checkpoints | 15 | Diagram and producer/consumer list |
| Audit schema, versioning, correlation | 20 | JSON examples, timestamp and actor explanations |
| Metrics, dashboards, alerts | 20 | Defined metrics, thresholds, owners |
| Failure, replay, and event safety tests | 15 | Test case table and observed results |
| Reconciliation, residual access detection | 15 | Findings and readback evidence |
| Audit protection and PII privacy | 10 | Retention, RBAC, redaction, integrity |
| Drill report | 5 | PASS/FAIL, remediation, owners |
| **Total** | **100** | **Passing threshold: 80 points, zero critical residual access overlooked** |

Points apply to the learning environment. Real operational policies must be approved by the organization, never inferred from a grading rubric.

## 15. Result Report Template

~~~markdown
# JML Audit and Monitoring Drill

Environment:
Policy version:
Audit schema version:
Participants and approvers:
Event IDs and correlation IDs:

| Case ID | Expected event/metric/alert | Observed | Evidence | Status |
|---|---|---|---|---|
| AM01 | Joiner checkpoints complete | ... | ... | ... |
| AM04 | Leaver revoke observed | ... | ... | ... |
| AM08 | Residual CRM grant detected | ... | ... | ... |
| AM09 | Collector gap surfaced | ... | ... | ... |

Findings:
- Severity:
- Affected target:
- Root cause:
- Owner and due date:
- Remediation:
- Verification evidence:

Final review:
~~~

Conclude completion only with end-to-end evidence linking **source event → policy decision → provisioning/deprovisioning action → actual access → audit/alert**. Monitoring must help operations detect and resolve drift, not merely render pretty charts.

## 16. Self-Assessment Questions

1. Why is a "SCIM update succeeded" log insufficient to prove a Leaver has no remaining access?
2. How do Event ID, Causation ID, and Correlation ID differ in purpose?
3. When the audit collector disconnects, what status should represent completeness?
4. Why should person IDs not be used as metric labels?
5. How do you verify a permission was removed from an IdP group yet remains via a local role?
6. When a stale Mover arrives after a Leaver, what details must audits and alerts show?
7. How do you preserve enough forensic evidence without logging tokens or unnecessary personal data?

**Conclusion:** A sound IAM lifecycle system must both execute permission changes accurately and **prove outcomes while detecting drift promptly**. Auditing provides accountability, monitoring surfaces issues, and reconciliation verifies actual access; combining all three minimizes residual access across Joiner–Mover–Leaver.
