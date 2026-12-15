# Detection Use Cases: From Threat Scenarios to Verifiable Detection Capabilities

## 1. Learning Objectives

After this lesson, learners can:

- Explain what a **detection use case** is and distinguish it from a detection rule, audit event, alert, incident, hunting hypothesis, and security control.
- Translate a risk and attack scenario into a **detection hypothesis**, identifying observable behaviors, telemetry sources, logic, scope, and success criteria.
- Author an implementable and testable use case specification, including **data contracts**, business context, exclusions, priority levels, and runbooks.
- Understand the steps from event collection, normalization, correlation, alert generation, and triage through outcome verification and finding management.
- Design positive, negative, boundary, delayed, and source-loss test data; evaluate false positives, false negatives, coverage, and latency.
- Organize **detection-as-code** alongside version control, regression testing, operational monitoring, and continuous **security assurance** evidence.

This lesson belongs to the **Detection engineering** chapter in the `SECURITY_SECURITY_ASSURANCE` service. The goal of the service is to evaluate **with evidence** that a system meets security objectives—from risk analysis, requirements, and security controls to testing, auditing, and finding remediation. Detection use cases translate those risks into behaviors to observe, executable rules, and evidence that detection capability continues operating across development and operations.

## 2. What Is a Detection Use Case?

A **detection use case** is a structured description of **a security-relevant behavior, situation, or event sequence** that an organization wants to detect, investigate, and handle. A complete use case must explicitly state:

1. **Why detect it?** Link to assets, security objectives, threat model, and impact.
2. **What to detect?** Observable behavior or state, including conditions and boundaries.
3. **Through which signals?** Data sources, events, identifiers, fields, latency, and coverage.
4. **How to detect it?** Logic, sequencing, time windows, enrichment, exclusions.
5. **What to do upon results?** Verification method, priority, recipients, runbook, escalation criteria, and response.
6. **How to know the use case works?** Test cases, acceptance criteria, KPIs, health monitoring, and verification evidence.

For example, "alert on unusual admin privilege changes" is an initial idea; to become an implementable use case, you must specify **which privileges count as privileged**, **whether changes succeeded or were merely requested**, **what constitutes valid approval**, **which IAM sources are in scope**, **how delayed logs are handled**, **who verifies**, and **what outcome proves control effectiveness**.

### 2.1. Distinguishing Related Concepts

| Concept | Function | Example |
|---|---|---|
| **Threat scenario** | Describes how a risk can materialize | Operations account compromised, granting admin access to an unauthorized identity |
| **Detection hypothesis** | Hypothesis about observable signals | If admin privileges are granted outside process, IAM audit will log a change event |
| **Detection use case** | Full specification: objective, telemetry, logic, triage, tests, and owner | Detect privileged role assignment without valid approval |
| **Detection rule / analytic** | A concrete logic implementation in a detection system | SQL query or SIEM rule |
| **Audit event / telemetry** | Input data reflecting an action or state | `iam.role_binding.created`, source actor, target role |
| **Alert** | Signal requiring review triggered by a rule | "Assignment of security-admin to service account without approval" |
| **Finding** | A verified violation or weakness requiring remediation | "Privileged role exists violating baseline" |
| **Incident** | Confirmed security event requiring handling under response process | Compromised account used admin privileges to modify resources |
| **Hunting hypothesis** | Proactive investigation hypothesis, possibly not yet automated | Search for short-lived privilege grants followed by data exports |

One use case may use **multiple rules and data sources**. Conversely, one rule may support multiple use cases, though each use case still needs its own objective, scope, owner, and acceptance criteria.

### 2.2. A Use Case Is Not a Log Checklist

Receiving sufficient logs is a necessary condition, not proof of an effective detection system. A program with thousands of event types yet lacking effective-privilege evaluation logic, approval reconciliation, runbooks, or pipeline health metrics still has assurance gaps.

A sound detection target ties to **material risk and actionability**. Millions of noisy alerts without an owner to handle them can be less useful than a small set of well-defined, testable use cases targeting critical behaviors.

## 3. From Threat Model to Detection Hypothesis

### 3.1. Reading Scenarios from the Defender's Perspective

Suppose a payment system has the following components:

- `payment-api` serving transaction APIs.
- An IAM system managing roles for users and service accounts.
- `report-service` exporting transaction data when authorized and approved.
- Cloud audit recording changes to IAM, networking, and data services.
- A SIEM collecting events from sources per logging policy.

**Scenario:** an attacker compromises an account with IAM administration rights and adds `security-admin` or `data-exporter` privileges to an identity they control. This action may prepare for accessing sensitive data or disabling monitoring.

To turn this scenario into a use case:

1. Identify the **bad condition** to prevent or detect: unauthorized privileged access assignment.
2. Analyze **observable actions**: adding an IAM role binding, modifying a policy, creating an access token, or updating a service principal.
3. Choose **authoritative sources**: IAM audit events and effective-permissions snapshots; optionally supplement with change management.
4. Define **suspicious behavior**: successful privilege change within the sensitive role set lacking matching approval.
5. Identify **potential noise**: legitimate changes in maintenance windows, approved migrations, ticketed break-glass access.
6. Define **what must be proven**: the rule emits an alert, on-call receives it, and sufficient evidence exists to verify permissions and act.

The hypothesis can be written as:

> If an identity is granted sensitive administrative privileges in production without a valid approval decision matching the exact actor, target, role, and scope, the system will record the change in an authoritative IAM source; the detector can reconcile against the approval register to open an alert requiring investigation.

**Hypothesis limitations:** if an attacker operates via an unaudited source, logs are disabled, events are lost, or privileges are granted indirectly via another group outside the logic, the use case may miss it. Explicitly document these limits as detection gaps with remediation plans.

### 3.2. Aligning with Attack Behavior Knowledge

**MITRE ATT&CK** can be used to support behavior classification and coverage mapping. For example:

- **T1098 – Account Manipulation:** modifying or adding privileges/accounts.
- **T1078 – Valid Accounts:** using legitimate identities for access.
- **T1562 – Impair Defenses:** actions degrading defensive mechanisms, such as modifying logging in specific contexts.

ATT&CK mapping helps readers understand **behaviors** and relationships across use cases; an ATT&CK tag alone is **not evidence** that a rule controls every technique or attack variant. One technique can have many implementations across products, environments, and attacker privileges.

### 3.3. Distinguishing Detection Objectives from Prevention Objectives

- **Preventive control:** RBAC, approval workflows, and policy-as-code block unauthorized changes.
- **Detective control:** audit events, correlation rules, and effective-permission monitors detect occurred deviations or failed attempts.
- **Corrective control:** revoke anomalous privileges, invalidate exposed sessions, and re-verify.
- **Assurance activity:** test scenarios, evaluate coverage, inspect evidence, and prove the entire process operates.

Do not use detection indefinitely to compensate for a preventable flaw; at the same time, preventive controls still need detection to spot misconfigurations, out-of-band changes, and out-of-scope behaviors.

## 4. Structure of a Complete Detection Use Case

A practical specification can be divided into the following groups:

| Field | Content to Describe | Illustrative Value |
|---|---|---|
| `use_case_id` | Unique, stable ID | `DET-IAM-002` |
| `title` | Behavior to detect, short and clear description | Privileged role assignment without approval |
| `threat_hypothesis` | When bad behavior occurs, what is observed | IAM audit records new role binding |
| `business_impact` | What is affected if missed | Access to sensitive data and system control |
| `scope` | Protected accounts/tenants/environments/assets | Production IAM, service principals |
| `security_control_ref` | Linked requirement/policy and risk | `IAM-PRIV-01` |
| `data_sources` | Signals to collect, collection points, latency | IAM audit + approval registry + IAM state |
| `required_fields` | Identity, role, scope, event time, outcome | Actor, target, assigned role, change ID |
| `detection_logic` | Conditions, timing, correlation, and exclusions | Success + sensitive privilege + no approval |
| `severity_policy` | Classification by impact and context | High for tenant-wide admin privileges |
| `triage_runbook` | Verification and response coordination | Check audit, ticket, effective permissions |
| `tests` | Passing, failing, negative, boundary, and data-fault cases | Valid grant, unauthorized grant, collector down |
| `operational_owner` | Team operating the rule and team receiving alerts | Detection engineering / SOC / IAM owner |
| `validation_status` | QA status, test timestamp, version | Verified in staging, pending prod canary |
| `coverage_gaps` | Uncontrolled sources or cases | Inherited permissions in some SaaS apps |
| `version` | Version of use case, rule, parser, and baseline | `1.2.0` |

Do not turn `title` into a specific SQL condition; keep the **use case objective** stable enough to switch SIEM backends or add rules without breaking traceability.

## 5. Defining Telemetry, Data Contracts, and Coverage

Detection logic only works within the bounds of received data. Therefore, a use case needs specific **telemetry requirements** before queries are written.

### 5.1. Data Sources by Behavior Type

| Behavior to Detect | Typical Data Source | Supporting Evidence |
|---|---|---|
| High-risk logins | IdP, authentication logs, MFA events | Identity policy, session state, device context |
| Admin privilege assignment | IAM/control-plane audit | Effective permissions, change approval |
| Firewall/public exposure changes | Cloud audit, network config snapshot | Path analysis, reachability test |
| Disabling security logging | Audit pipeline events, config control plane | Sink health, independent heartbeat, logging config |
| Bulk sensitive data downloads | App/database/data access audit | Job ID, dataset classification, storage policy |
| Privileged workload creation | Kubernetes API audit, admission | Running PodSpec, Pod Security, cluster RBAC |
| Anomalous artifact build/run | CI/CD, registry, admission, runtime inventory | Image digest, signer/provenance, deployment record |

Coverage must consider **every account/project/subscription/region/cluster/tenant** in scope, not just "already connected" sources. New assets, serverless functions, DR environments, or partner connections can become blind spots.

### 5.2. An Event Contract for an IAM Use Case

Example synthetic normalized event:

```json
{
  "event_id": "evt-7051",
  "event_type": "iam.role_binding.created",
  "schema_version": "1.0",
  "occurred_at": "2026-11-28T03:30:00Z",
  "ingested_at": "2026-11-28T03:30:03Z",
  "source": "iam-control-plane",
  "environment": "production",
  "tenant_id": "tenant-a",
  "actor_principal_id": "admin-42",
  "target_principal_id": "svc-reports",
  "resource_scope": "tenant-a/reports",
  "assigned_role": "security-admin",
  "outcome": "success",
  "change_id": "CHG-1842",
  "request_id": "req-831"
}
```

Key fields:

- **`event_id`:** deduplication and tracing back to the original event.
- **`event_type`, `outcome`:** ensures the rule does not mistake a denied request for granted privileges.
- **`occurred_at` / `ingested_at`:** detects late-arriving events and measures detection latency.
- **`actor_principal_id`:** identity that performed the change.
- **`target_principal_id`:** identity receiving the privilege; differs from actor in many scenarios.
- **`assigned_role`, `resource_scope`, `tenant_id`:** enables assessment of effective privilege and blast radius.
- **`change_id`:** merely a reference to verify against a trusted approval system; **does not self-attest approval**.

Events may also carry needed session/device/network context, but never copy tokens, cookies, private keys, or full payloads containing sensitive data into alerts.

### 5.3. Data Quality Directly Impacts Detection

Criteria must be set for:

1. **Completeness:** does the source record all required actions? Does the parser drop any fields?
2. **Correctness:** do event type and outcome accurately reflect the action/commit?
3. **Timeliness:** how fast do events reach the SIEM? Is there queue backlog?
4. **Identity resolution:** are accounts/service principals mapped consistently across renames?
5. **Schema compatibility:** producer upgrades do not break rules.
6. **Deduplication:** replayed events from retries are not counted as multiple actions.
7. **Ordering:** correlation handles late-arriving and out-of-order events.
8. **Source integrity:** accept data only from trusted producers; restrict log modification/deletion rights.

For example, if a service principal changes its display name while keeping its resource ID, correlation should use the **stable ID**, avoiding matching solely on display name.

### 5.4. Data Readiness Gate

Do not promote a use case to production expecting "the rule will work" when required telemetry is unready. Minimum checks before enabling alerts:

- Data source is connected for the right scope and has an owner.
- Required fields are present with stable data types.
- Success/denied/failed events are distinguished.
- Latency and queryability have been verified.
- Alerts exist when sources or parsers disconnect, plus an `UNKNOWN` policy for data-loss zones.
- A test case verifies a real action produces a record at the sink, not only at the producer.

## 6. Designing Detection Logic: From Simple Conditions to Correlation

### 6.1. Simple vs. Composite Conditions

A simple rule may search for **all admin privilege assignments**. This rule may work as an audit feed or informational alert, yet creates heavy noise if operations teams perform frequent legitimate changes.

A richer, context-aware use case combines:

```text
IAM role binding changed successfully
              +
New privilege is in sensitive role list
              +
Scope is production or critical asset
              +
No valid approval for exact actor/target/role/scope/time
              ↓
Alert "Privileged role assignment requires investigation"
              ↓
Triage: effective permissions + actor + approval + audit history
```

However, **not finding an approval in query data** could result from a broken connector or an unsynchronized approval system. If the approval source is unavailable, the status should be **verification required/UNKNOWN**, not an assertion of violation. Good design distinguishes **approval truly does not exist** from **unable to verify approval**.

### 6.2. Common Logic Components

| Component | How It Is Used | Risk If Missing |
|---|---|---|
| Filter / matching | Filter by event type, outcome, asset, environment | Irrelevant alerts or dropping the wrong event type |
| Aggregation / threshold | Multiple failures within a window | False positives if normal traffic is ignored |
| Sequence / correlation | Role grant → data access → export | Fails to connect behaviors spread across sources |
| Enrichment | Owner, criticality, baseline, business calendar, threat intel | Cannot distinguish high vs. low risk |
| Suppression/dedup | Group repeated events sharing use case and entity | Alert storms and inaccurate count reporting |
| Exception / allowlist | Approved changes, specialized services | Blind spots if allowlists are overly broad or never expire |
| Time/window | Define temporal relationship between behaviors | Misses late events or corrupts correlation |
| Severity/risk scoring | Prioritize handling by asset and impact | Rigid, uninformative severity levels |
| Health/coverage check | Monitor sources and rule execution | Silence from data loss mistaken for "no incidents" |

### 6.3. Time Windows and Late-Arriving Events

Suppose a rule runs every five minutes. An event occurs at 10:00 but reaches the SIEM at 10:18. If the rule filters only `occurred_at >= NOW() - INTERVAL '5 minutes'`, the event may **never be evaluated**.

Considerations:

- Use `ingested_at` to select **newly received events** each cycle, then use `occurred_at` for behavior timing.
- Maintain a **lookback window** larger than the execution interval and **deduplicate** by event ID/correlation ID.
- Use watermarks or event-time windows with allowed lateness in streaming engines.
- Define handling when events exceed lateness thresholds: still emit findings noting the delay, or use batch reconciliation.
- Monitor source clock skew and avoid assuming all event sources share the same clock.

Optimization must balance latency SLOs, data scale, cost, and risk level; no single window fits every use case.

## 7. Primary Example: Detecting Unapproved Privileged IAM Assignments

### 7.1. Verifiable Use Case Specification

| Attribute | Description |
|---|---|
| ID | `DET-IAM-002` |
| Name | Privileged role assignment without valid approval |
| Hypothesis | An out-of-process admin role grant appears as a successful IAM audit event without a matching valid approval |
| Scope | Production accounts/identities subject to mandatory IAM audit |
| Target | Detect within approved SLO from when event appears at source |
| Primary source | IAM audit events with accurate `event_type` and `outcome` |
| Supporting sources | Approved change registry, IAM effective permissions, asset classification |
| Condition | Successful privileged role grant and no valid approval for that exact change |
| Exclusions | Break-glass changes with a dedicated, time-bound approval mechanism—still logged and reviewed |
| Severity | Based on privilege level, asset, production zone, data exposure, and takeover potential |
| Responders | SOC coordinating with IAM owner and asset owner |
| Closure criteria | Verified legitimate or deviation revoked and effective permissions verified, with evidence |
| Residual risk | Uninventoried IAM sources, group-inherited privileges, or dropped events |

### 7.2. Repository Specification Structure

YAML example as a **use case specification**, not a default schema for a specific SIEM:

```yaml
id: DET-IAM-002
title: "Privileged role assignment without valid approval"
version: "1.0.0"
status: "ready_for_validation"
threat:
  scenario: "Identity granted administrative privileges outside process"
  techniques: ["T1098", "T1078"]
scope:
  environments: ["production"]
  asset_classes: ["iam-principal", "service-principal"]
requirements:
  security_control: "IAM-PRIV-01"
  expected: "All administrative role grants must have valid approval"
telemetry:
  primary: "iam.role_binding.created"
  required_fields:
    - event_id
    - occurred_at
    - ingested_at
    - actor_principal_id
    - target_principal_id
    - tenant_id
    - assigned_role
    - resource_scope
    - outcome
  enrichment:
    - "approved_changes"
    - "iam_effective_permissions"
logic:
  event_outcome: "success"
  privileged_roles: ["org-admin", "security-admin"]
  approval_match: "same change, actor, target, role, scope and time"
  dedup_key: "event_id"
response:
  owner: "soc"
  escalation: "iam-platform-owner"
  runbook: "RB-IAM-002"
tests:
  - "grant-without-approval"
  - "grant-with-valid-approval"
  - "failed-grant"
  - "delayed-event"
  - "approval-source-unavailable"
```

In real implementations, `privileged_roles` must be generated/maintained from the IAM product's **effective-permissions catalog** and organizational policy. Do not assume only role names containing "admin" carry critical privileges; a custom role able to edit IAM or read sensitive data can be equally dangerous.

### 7.3. Illustrative SQL Logic

Assume the SIEM uses a database supporting PostgreSQL syntax with:

- A normalized `audit_events` table containing the fields from the event example.
- An `approved_changes` table managed by the change-management system, with `change_id`, `tenant_id`, `actor_principal_id`, `target_principal_id`, `assigned_role`, `resource_scope`, `status`, `approved_at`, `valid_from`, and `valid_until`.
- A separate mechanism monitoring **connectivity and freshness of `approved_changes`**; run "missing approval" logic only when this source is confirmed trustworthy.

A query detecting newly received privileged events without matching approvals:

```sql
WITH privileged_grants AS (
    SELECT
        event_id, occurred_at, ingested_at,
        tenant_id, actor_principal_id, target_principal_id,
        assigned_role, resource_scope, change_id
    FROM audit_events
    WHERE event_type = 'iam.role_binding.created'
      AND outcome = 'success'
      AND environment = 'production'
      AND assigned_role IN ('org-admin', 'security-admin')
      AND ingested_at >= NOW() - INTERVAL '30 minutes'
)
SELECT
    g.event_id,
    g.occurred_at,
    g.actor_principal_id,
    g.target_principal_id,
    g.assigned_role,
    g.resource_scope,
    g.tenant_id
FROM privileged_grants AS g
WHERE NOT EXISTS (
    SELECT 1
    FROM approved_changes AS a
    WHERE a.change_id = g.change_id
      AND a.tenant_id = g.tenant_id
      AND a.actor_principal_id = g.actor_principal_id
      AND a.target_principal_id = g.target_principal_id
      AND a.assigned_role = g.assigned_role
      AND a.resource_scope = g.resource_scope
      AND a.status = 'approved'
      AND a.approved_at <= g.occurred_at
      AND a.valid_from <= g.occurred_at
      AND g.occurred_at < a.valid_until
);
```

**Intentional limitations:**

- This is **illustrative logic**, not a complete production rule. Datasets, schemas, and approval tables are assumed; adapt to your SIEM platform.
- If the approval registry disconnects, lags sync, or returns incomplete data, **do not conclude with certainty** that "no approval exists." The use case status should report `UNKNOWN / approval_source_unavailable` and fire a separate data-health alert.
- The 30-minute `ingested_at` window is purely illustrative. Real schedules need watermarks or overlapping windows, checkpoint storage, and `event_id` deduplication to avoid misses or duplicate alerts.
- A role change may occur across multiple APIs/providers or via permission groups. Add event-type mappings and **effective permissions** calculation.
- Events are treated as `success` per the IAM source contract; triage must still verify whether the role remains effectively active.
- Field-level approval matching is insufficient if the approver lacked authority or the approval was revoked; add process-level checks.
- Role lists and rules must be updated when the IAM provider changes products, schemas, or semantics.

### 7.4. Correlating Multiple Events to Increase Context

If the same principal receives a new privilege and shortly thereafter exports sensitive data, priority may rise. Logic example:

```text
A: iam.role_binding.created
  - outcome = success
  - target = principal X
  - role in sensitive group
          ↓ within 30 minutes by event time
B: data.export.completed
  - actor = principal X
  - dataset in sensitive group
  - outcome = success
          ↓
Enrich: approval, resource criticality, job ID, actor history
          ↓
Alert: privilege grant followed by sensitive export
```

Requires **matching scope/tenant**, aligned timestamps, trusted event types, late-arrival handling, and distinguishing service identities from the human initiator of a job. An event sequence is an **investigative signal**, not self-sufficient proof of malicious intent or an attack.

### 7.5. Why Could It Still Miss Cases?

This hypothesis does not catch every case, such as:

- Attacker already held administrative privileges before the use case was deployed.
- Privileges expanded indirectly via group membership or custom policies outside the role list.
- Control-plane log records only that the request was accepted, without proving effective state.
- Collector disconnected without backfilling, or a new IAM account is missing from inventory.
- Attacker uses existing valid privileges to access data without changing roles.
- Approval record was tampered with by a privileged principal inside the change-management system.

Document these limitations in `coverage_gaps`, linking supplementary use cases and corresponding preventive controls. Do not treat a rule passing perfectly on test fixtures as covering an entire attacker tactic.

## 8. Rule-Based, Threshold, Behavioral, and Sequence Detection

### 8.1. Signature / Fixed-Condition Detection

Examples: disabling audit logging or granting cluster-wide privileges. Advantages: relatively easy to explain and verify, generally suited to high-risk events that are rarely legitimate.

Limitation: logs must match schema and behaviors must match patterns; attackers can use equivalent paths omitted from the catalog.

### 8.2. Threshold Detection

Example: failed logins for one principal exceeding a threshold within 10 minutes. Thresholds must reflect normal data and risk, accounting for automated traffic, shared NAT addresses, time zones, tenancy, service accounts, and distributed tactics.

If a rule counts all login failures per IP, a corporate proxy can cause false positives. If it counts only per actor, a password-spraying campaign across hundreds of accounts can be missed. That is why a use case may need **multiple complementary analytics**.

### 8.3. Sequence / Correlation Detection

Example: create access key → access rare resource → change log settings. This adds context, yet requires:

- Reliable correlation keys (`principal_id`, `tenant_id`, `resource_id`).
- Time-window rules and allowed lateness.
- Confirming successful outcomes at each step.
- Handling duplicate and out-of-order events.
- Fallback handling when one source in the chain drops out.

Adding more mandatory sources can **reduce recall** if one step goes unaudited. Consider a high-confidence "A AND B" expression paired with a simpler rule for "A on critical assets" to avoid total blindness when B is missing.

### 8.4. Anomaly / Statistical Detection

Behavioral baselines can cover unusual login hours, service principals calling rare APIs, or export volume spikes. Key points to clarify:

- Baseline training dataset, warmup period, and segmentation by user/service/tenant.
- Normal seasonal shifts or post-release changes.
- Thresholds and explainability of why an alert fired.
- Conditions warranting investigation rather than automatically asserting an attack.
- Handling missing data, unrepresentative data, and environment changes.

An anomaly result is a **signal of deviation from a model**, not standalone proof of malice.

## 9. Severity, Context, and Prioritization Policy

A triggered alert does not necessarily require the same response level in every situation.

| Factor | Question | Impact on Priority |
|---|---|---|
| Privilege level | Can the newly granted privilege alter IAM, read secrets, or disable logging? | Broad privileges increase risk |
| Asset | Does it involve production, sensitive data, or identity systems? | Critical assets get higher priority |
| Exposure | Do actor/target have external access or public endpoints? | Increases exploitability |
| Data confidence | Does the event have complete fields, authenticated source, and verified approval? | Missing data lowers conclusion certainty |
| Business context | Is there an approved change ticket or release/maintenance window? | Reduces noise without erasing traces |
| Follow-on behavior | Any exports, new tokens, firewall edits, or logging disables? | May require rapid escalation |
| Compensating controls | Strong MFA, session restrictions, policy denies, network isolation? | Affects residual impact assessment |

**Rule severity** should serve as an initial priority; analysts or controlled automation may adjust it based on context. Do not automatically assign **Critical** to every alert containing the word "admin," nor downgrade severity solely because an event came from an internal IP.

### 9.1. Managing Allowlists and Exceptions

A valid exclusion must specify **asset/actor/role/scope**, rationale, approving owner, expiration date, and compensating evidence. For example:

- Do not ignore **all** activity from a shared deploy account.
- You may lower priority for a **specific approved change**, within the right time window, on the right resource.
- Still retain audit logs and evaluation results for traceability.
- If the approval record expires or scope changes, the exclusion must automatically cease applying.

An overly broad or non-expiring allowlist can create a **blind spot** harder to detect than a noisy rule.

## 10. From Alert to Triage and Runbook

A detection use case creates value only when operators know **what to do after an alert fires**.

### 10.1. Minimum Alert Information

```yaml
alert_id: ALERT-2026-0142
use_case_id: DET-IAM-002
rule_version: "1.0.0"
status: OPEN
severity: HIGH
detected_at: "2026-11-28T03:31:05Z"
event_time: "2026-11-28T03:30:00Z"
actor_principal_id: admin-42
target_principal_id: svc-reports
tenant_id: tenant-a
assigned_role: security-admin
resource_scope: tenant-a/reports
reason: "Privileged role grant without matching approved change"
source_event_ids:
  - evt-7051
evidence_refs:
  - "evidence://iam/audit/evt-7051"
  - "evidence://iam/state/svc-reports"
owner: soc
runbook_ref: RB-IAM-002
```

This is an **illustrative record**, not an actual occurred alert. `reason` must match the actual evaluation condition, assuming the approval registry is operational with complete data; if approval could not be checked, use a distinct reason.

### 10.2. Runbook for Handling Privilege Assignment Alerts

1. **Verify source:** inspect raw event, outcome, event ID, tenant, schema, event time, and data quality.
2. **Verify change:** pull effective permissions and binding history from the IAM API; distinguish active privileges from revoked roles.
3. **Reconcile approval:** inspect ticket/approval from an independent source—approver, scope, expiry, and actor.
4. **Assess risk:** what can the specific privilege do, and which assets/data may be affected?
5. **Check related activity:** sessions, tokens, data access, policy/logging changes after privilege grant.
6. **Coordinate:** contact IAM owner, operations on-call, and incident response per thresholds; avoid making edits before verifying business impact.
7. **Remediate per playbook:** if unauthorized, revoke binding, restrict sessions/tokens, and investigate credentials by risk level.
8. **Recheck and close:** verify effective permissions, audit trail, root cause, corrective action, resolution time, and owner.

Cases showing signs of compromise must escalate to **incident response**; for legitimate changes where the rule still alerted, improve enrichment or approval matching. Both outcomes should be labeled during triage to measure quality.

### 10.3. Rules for Automated Response

Automatically disabling accounts or revoking roles can reduce impact time, yet can also lock out break-glass accounts or disrupt operations. For auto-remediation, require:

- High-confidence trigger conditions, tiered by risk level.
- Narrow scope of automation actions and privileges.
- Safeguards protecting critical system accounts.
- Before/after logging, rollback mechanisms, and blast-radius controls.
- Verification sequence for the automation's own changes and owner notification.

Recommend automated responses only after the organization verifies impact and establishes recovery procedures. Do not treat every alert as sufficient authorization for destructive actions.

## 11. Designing Detection Use Case Tests

A specification may read accurately while the rule still misses events due to schema, clock, join, parsing, or approval-system defects. Testing must cover **both logic and data flow**.

### 11.1. Test Matrix for DET-IAM-002

| Case | Input Data | Expected |
|---|---|---|
| TC-01 | Successful `security-admin` grant, no approval, healthy sources | Generates alert |
| TC-02 | Successful grant, valid approval matching actor/target/role/scope/time | No "unapproved" alert; audit retained |
| TC-03 | Grant request denied, `outcome=denied` | Do not alert "privilege granted"; separate denied-attempt use case if applicable |
| TC-04 | Standard role grant outside privileged baseline | Does not trigger this rule |
| TC-05 | Change ID present, yet approval expired | Generates alert |
| TC-06 | Approval on same ticket, yet different target or scope | Generates alert |
| TC-07 | Approval created after role was already granted | Generates alert or requires investigation per policy |
| TC-08 | Duplicate audit event sent with same `event_id` | Only one detection logic event/alert |
| TC-09 | Audit event arrives 18 minutes late | Still evaluated via ingestion time/allowed lateness |
| TC-10 | Approval source disconnects | `UNKNOWN` for approval condition plus health alert; do not assert unauthorized |
| TC-11 | IAM source drops logs during test window | Coverage FAIL/UNKNOWN; do not infer "no grants" |
| TC-12 | Role granted indirectly via group membership | Test gap or complementary rule detecting inherited privileges |

### 11.2. Test Hierarchy

- **Schema/unit tests:** parser and normalizer preserve required fields, handle enums, NULLs, timezones, and field renames.
- **Rule unit tests:** positive, negative, boundary, and malformed fixtures with explicit expected alerts.
- **Replay/integration tests:** send synthetic audit events into a test environment and verify parser, enrichment, and rule backend.
- **End-to-end tests:** perform a controlled change in an authorized environment and verify the alert reaches its destination with sufficient evidence.
- **Adversary emulation / purple-team exercise:** simulate authorized threat behaviors to assess signals, detection time, triage, and response.
- **Continuous validation:** test periodically, especially after changes to IAM provider, logger, schema, SIEM rules, baselines, or topology.

Do not create activities that disrupt production security controls solely to test a rule when staging, canaries, or explicitly scoped and authorized test events can be used.

### 11.3. Avoid Tests That Self-Validate Code

If unit tests generate input data using the exact same transform function as the rule, the test can repeat implementation bugs. Use independent contract-based fixtures and at least one end-to-end check driven by a **controlled real action**. When live testing is impossible, state the proof level explicitly: "logic verified with fixtures" differs from "runtime detection verified."

## 12. Detection-as-Code and Rule Development Workflow

Detection engineering should operate like version-controlled software:

```mermaid
flowchart TD
    A["Risk / threat hypothesis"] --> B["Use case specification"]
    B --> C["Telemetry contract + readiness"]
    C --> D["Rule implementation + unit tests"]
    D --> E["Peer review + security approval"]
    E --> F["Staging replay / integration"]
    F --> G["Deploy + canary / shadow mode"]
    G --> H["Production validation + evidence"]
    H --> I["Monitoring + tuning + regression"]
    I --> B
```

### 12.1. Artifacts Typically Version-Controlled

- Use case YAML/Markdown with objectives, scope, and hypotheses.
- Rule source: Sigma, SQL, KQL, SPL, or SIEM-supported language.
- Parsers, field mappings, normalization schemas, and enrichment definitions.
- Positive/negative fixtures, test harnesses, expected outcomes.
- Health dashboards, runbooks, alert routing, and owners.
- Baseline/policy refs and ATT&CK mapping versions where used.
- Change history, approvals, release versions, rollback plans, and test results.

**Sigma** is a generic format for describing many log detection rules in structured YAML; conversion to a specific SIEM depends on backends, field mappings, and semantics. A rule that "converts successfully" still requires testing against real data and engines, as string comparisons, lists, Unicode, NULLs, and time windows can differ.

### 12.2. Release Process

1. Receive requirement and confirm input data availability.
2. Author logic, define labels, and create test fixtures.
3. Review code, query cost, sensitive data handling, and performance.
4. Run in **shadow/dry-run** or canary on a controlled asset set to observe noise.
5. Verify alert routing paths, trigger latency, owner, and runbook.
6. Promote to production upon approval, recording version and timestamp.
7. Monitor health, data quality, alert counts, triage outcomes, and coverage.
8. Tune based on evidence; if logic changes, run regression tests.

When changing **schema or scope**, update version and acceptance criteria. When editing a rule to cut false positives, verify **no increase in false negatives** on critical risk behaviors.

## 13. Measuring Detection Quality: Effectiveness and Metric Limits

### 13.1. Precision and Recall

On a dataset with trustworthy labels:

- **True positive (TP):** valid alert corresponding to a target behavior.
- **False positive (FP):** alert generated that does not belong to the target behavior.
- **False negative (FN):** target behavior occurred, yet the rule emitted no alert.
- **True negative (TN):** no target behavior occurred and the rule emitted no alert.

Formulas:

\[
\text{Precision} = \frac{TP}{TP + FP}
\]

\[
\text{Recall} = \frac{TP}{TP + FN}
\]

\[
\text{F1} = \frac{2 \cdot \text{Precision} \cdot \text{Recall}}{\text{Precision}+\text{Recall}}
\]

**Limitation:** in a real SOC, knowing exact FN is difficult because missed behaviors are not fully observed. Precision measured on **labeled alerts** also depends on investigation quality and sampling bias. Therefore, combine ground-truth tests, purple-team exercises, replays, and coverage audits rather than claiming absolute recall.

### 13.2. Operational Metrics

| Metric | Proper Interpretation | Common Misinterpretation |
|---|---|---|
| **Use case coverage** | Number of critical scenarios with validated use cases / total identified critical scenarios | Coverage by rule count does not equal coverage by risk |
| **Telemetry coverage** | Proportion of required assets/sources successfully collected on time | Dropping un-onboarded assets from the denominator |
| **Detection latency** | Time from behavior occurrence to alert; report ingestion and rule processing separately | Using only SIEM ingest time |
| **MTTD** | Mean time from behavior occurrence to detection per definition | Missing event time or clock skew |
| **Alert-to-case rate** | Proportion of actionable alerts converted into cases/findings per criteria | Do not equate this rate with precision |
| **False positive rate** | False-alarm rate on a clearly defined labeled dataset | Cannot be reliably computed without labels |
| **Triage time** | Time from alert to investigation decision | Hiding wait time for data or owners |
| **Rule health** | Successful execution rate, latency, data source availability | Silence from broken rules mistaken for "safe" |
| **Regression success** | Mandatory test suite passing after edits | Tests containing only positive cases |
| **Exception aging** | Count of active/overdue exceptions | Exceptions counted indefinitely as PASS |

Fewer alerts do not automatically mean a better rule: it could reflect sound tuning, yet it could also reflect lost logs or a disabled rule.

### 13.3. Scoped Interpretation Example

Suppose a test set of 100 ground-truth scenarios contains 30 unapproved privilege grants and 70 legitimate grants. The rule emits 25 true alerts and 5 false alerts; 5 unauthorized scenarios are missed.

Then on **this test set**:

- `TP = 25`, `FP = 5`, `FN = 5`, and `TN = 65`.
- `Precision = 25 / 30 ≈ 83.3%`.
- `Recall = 25 / 30 ≈ 83.3%`.

Do not extrapolate those two percentages to production if the test set does not cover real IAM configurations, volumes, attack paths, and missing-data scenarios.

## 14. Managing Data Gaps and Detection Debt

A use case may be "deployed" yet not "assurance-ready" due to remaining gaps:

- Certain tenants do not log data access audits.
- Provider changed event types after an upgrade and the parser does not yet support them.
- Approval registry is out of sync with IAM, causing uncertain conclusions.
- Privileges granted via groups or custom policies while the analytic checks only direct roles.
- Cloud audit does not yet cover all regions.
- Event ingestion lags behind SLO, causing correlation misses.
- Log sink lacks appropriate tamper/deletion protections.
- No operational owner or unverified runbook.

These limitations are **detection gaps/debt** needing owners and plans—do not hide them behind a "rule enabled" status.

### 14.1. Realistic Use Case Lifecycle States

| Status | Meaning |
|---|---|
| `PROPOSED` | Need/risk identified, feasibility under evaluation |
| `DESIGNED` | Hypothesis, logic, telemetry, tests, and owner documented |
| `IMPLEMENTED` | Rule exists, yet not proven end-to-end |
| `VALIDATED` | Appropriate tests executed with evidence within scope |
| `OPERATIONAL` | Rule health monitored, triage active, periodic testing running |
| `DEGRADED` | Data loss, parser errors, overdue lag, or rule issue |
| `RETIRED` | Replaced or risk eliminated; decision and history documented |

Organizations may choose different names, yet should avoid conflating "rule written" with "detection capability proven." When telemetry is lost, a **deployed use case is no longer assurance-eligible** for the affected scope.

## 15. Assurance Evidence for Detection Use Cases

A useful assurance conclusion rests on the chain:

**Threat/risk → Control objective → Detection use case → Telemetry/data contract → Rule version → Test evidence → Runtime evidence → Alert triage → Remediation & recheck.**

### 15.1. Assessment Record Template

```yaml
assessment_id: DET-ASMT-2026-018
use_case_id: DET-IAM-002
use_case_version: "1.0.0"
rule_version: "1.0.0"
environment: staging
scope:
  tenant: tenant-a
  iam_provider: primary-iam
baseline_control: IAM-PRIV-01
test_id: TC-01
test_scenario: "Privileged role grant without valid approval"
expected:
  should_alert: true
observed:
  alerted: true
  alert_id: ALERT-TEST-018
  evidence_event_id: evt-test-018
  detection_latency_seconds: 12
data_health:
  iam_audit: healthy
  approvals: healthy
  missing_fields: []
result: PASS
checked_at: "2026-11-28T04:15:00Z"
evidence_ref: "evidence://detection/DET-ASMT-2026-018"
owner: detection-engineering
```

This is **illustrative data**, not an actual test result. A `PASS` record in **staging** proves the specific test case works in the recorded scope and version. It does not mean the use case is proven in production.

### 15.2. Evidence Quality Criteria

| Criterion | Question |
|---|---|
| **Right use case** | Does it include ID, version, hypothesis, and linked control/risk? |
| **Right scope** | Account/tenant/region/cluster/asset class and environment specified? |
| **Right logic** | Source rule and translated/running backend version present? |
| **Right data** | Event contract, authoritative source, schema, data health, and latency included? |
| **Right test** | Test scenario, input conditions, expected/observed, and results reproducible? |
| **Trustworthy** | Is evidence protected against unauthorized edit/delete, with checksum/audit where needed? |
| **Right conclusion** | Missing-data conditions, false positives, potential false negatives, and limitations checked? |
| **Owner and action** | Do gaps and findings have owners, SLAs, fix plans, and rechecks? |

### 15.3. Distinguishing Evidence Levels

1. **Design evidence:** threat hypothesis docs, use cases, control mappings.
2. **Implementation evidence:** rule code, field mappings, deployment configs, and reviews.
3. **Test evidence:** fixture/replay/live simulation for must-detect and must-not-alert cases.
4. **Operational evidence:** real data sources present, rules executing, alert routing working, analyst triage, and health monitoring.
5. **Remediation evidence:** bugs/gaps fixed, retested, and conclusions signed off appropriately.

If only design and unit tests exist, do not write a conclusion claiming "detection capability operates continuously in production."

## 16. Other Use Case Examples for Comparison

### 16.1. Detecting Disabled Audit Logging

- **Risk:** attacker or faulty automation disables audit collection to conceal activity.
- **Signals:** control-plane events modifying audit configuration, audit sink policies, and heartbeat/health checks.
- **Logic:** changes reducing logging capability, paired with baseline mismatches or missing approvals.
- **Evidence:** change event, logging config snapshot, sink health, outage timestamp, and recheck.
- **Limitation:** if the event-emitting system itself is disabled, no "logging disabled" event may exist; therefore require **independent configuration checks** and "silence" monitoring.

### 16.2. Detecting Highly Privileged Kubernetes Workloads

- **Risk:** compromised workload could abuse host privileges.
- **Signals:** Kubernetes audit on Pod/Deployment creation, admission logs, actual running PodSpec.
- **Logic:** Pod in sensitive namespace running privileged/hostPath or escalating privileges against baseline.
- **Evidence:** admission decision, Pod UID, runtime PodSpec, namespace policy, and image identity.
- **Limitation:** inspecting manifests alone misses older Pods; admission may reject attempts, so distinguish **attempts** from **runtime violations**.

### 16.3. Detecting Anomalous Account Login Behavior

- **Risk:** use of compromised credentials.
- **Signals:** IdP login success/failure, MFA, device, session, identity risk.
- **Logic:** login from unusual device/history combined with MFA changes or sensitive access.
- **Evidence:** events, context sources, and verification from the IAM owner.
- **Limitation:** legitimate IP/timezone shifts, NAT, proxies, travel, and automated flows can cause noise; do not conclude compromise from "unusual location" alone.

These three examples illustrate a common principle: **a single detection objective often requires combining action events, effective state, and source health**.

## 17. Case Study: Rule Still Enabled Yet System Lost Detection Capability

**Context:** an organization monitors admin privilege grants using `DET-IAM-002`. The SIEM dashboard shows the use case "Enabled." Over one week, alerts drop to 0. Operations assumes security posture improved.

Subsequent investigation reveals:

- A new production tenant was created without registering with the audit collector.
- The IAM producer switched to a new event schema, leaving `assigned_role` unpopulated by the old parser.
- The approval enrichment service occasionally timed out.
- The rule continued running on schedule and returning "0 matches."

### 17.1. Valid vs. Invalid Conclusions

| Observation | Invalid Conclusion | Valid Conclusion |
|---|---|---|
| Rule job ran successfully | All IAM sources are monitored | Only proves the scheduler/query threw no errors |
| 0 alerts | No suspicious privilege changes occurred | Insufficient evidence when telemetry and parser are broken |
| New tenant absent from events | Tenant had no sensitive activity | Potential inventory/coverage gap |
| `assigned_role` field is NULL | No privileged roles were granted | Parser/schema gap prevented filter condition from matching |
| Approval service timed out | No approval existed | Approval status could not be verified |

### 17.2. Assurance Recovery Plan

1. Mark the use case **DEGRADED** across the affected scope and time window.
2. Identify the exact missing tenant, event type, timeframe, and fields.
3. Restore the IAM collector, update the parser, validate schema with independent fixtures.
4. Process backlog or backfill from authoritative sources if data remains.
5. Reconcile IAM change history and effective permissions to uncover missed actions.
6. Re-run positive/negative tests, delayed events, and approval-source failure cases.
7. Verify alert routing and query status in production.
8. Log a finding for the telemetry gap, owner, root cause, and recheck result.

If no source data remains for backfill, retain **UNKNOWN for the blind period** and use supporting sources to reduce uncertainty. You cannot definitively reconstruct every action from lost data.

## 18. Practical Exercises

**Scenario:** an enterprise manages financial applications on cloud and Kubernetes, with CI/CD pipelines, IAM, an IdP, a SIEM, and a change-approval repository. The security team placed these items in the backlog:

| Code | Scenario |
|---|---|
| A | A service principal is granted a role with sensitive data read access without approval |
| B | A new production Pod is created with `privileged: true`; admission policy may have permitted an exception |
| C | 25 failed logins from the same NAT IP within 10 minutes |
| D | Cloud audit logging is disabled, after which the collector stops sending heartbeats |
| E | An identity with database read access is granted data export privileges and immediately creates an export job |
| F | A network change monitoring rule fires no alerts because one region was never onboarded |

**Tasks:**

1. Select the **two highest-priority use cases** by system risk and explain why; specify missing information needed before deciding.
2. For each use case, draft a specification with ID, threat hypothesis, security objective, scope, source, required fields, logic, exclusions, severity, owner, and runbook.
3. Write **at least six test cases** covering positive, negative, late-arriving event, duplicate, parser failure, and missing source.
4. Explain how to distinguish **attempted**, **denied**, and **completed** events; where needed, indicate which runtime state must be inspected afterward.
5. For use case A, propose how to reconcile approval across target, role, scope, actor, and time; explain why `change_id` alone in an audit event is insufficient.
6. For use case B, explain why you must inspect both the **running Pod** and the **admission decision**, not just YAML in Git.
7. For use case C, clarify the impact of shared NAT IPs and password-spraying behaviors; propose adding identity/tenant context.
8. For use cases D and F, design health monitoring so the system reports **DEGRADED/UNKNOWN** when data is insufficient.
9. Define finding closure conditions and before/after evidence records following control remediation.
10. Construct three KPIs demonstrating **coverage, detection latency, and triage quality**.

### Self-Assessment Hints

- **A:** a successful unapproved role grant is high priority if the role confers sensitive access; requires an effective-permissions snapshot.
- **B:** if admission blocked the Pod, it is a prevented attempt; if a privileged Pod is running against baseline, it is a runtime violation. Exceptions must be checked for validity and expiration.
- **C:** 25 login failures on one NAT IP do not suffice to conclude brute force; require actor, tenant, time, MFA, request type, and activity baseline.
- **D:** the audit-change event source itself may vanish when logging is disabled; add independent config monitors and heartbeat sources.
- **E:** grant → export correlation increases risk, yet does not alone prove malice; verify job, approval, and accessed data.
- **F:** this is a **coverage gap** despite the scheduler running cleanly; include the un-onboarded region in the KPI denominator.

A satisfactory solution must connect **risk → use case → data → logic → test → alert → triage → verifiable evidence**, explicitly stating limitations and remediation owners.

## 19. Common Mistakes

1. **Confusing a use case with a query:** writing a rule without defining risk, scope, evidence, and runbook.
2. **Choosing rules because logs happen to exist:** ignoring high-risk behaviors that lack telemetry or lost visibility.
3. **Using semantically ambiguous event types:** confusing denied requests with successful changes.
4. **Failing to check source data:** parser missing fields or new tenants leaving rules silent.
5. **Trusting self-reported `approval_ref`:** failing to reconcile against a trusted approval store and approval conditions.
6. **Testing only positive cases:** missing false positives, boundary bugs, or overly broad exclusions.
7. **Ignoring late arrivals:** rules dropping events due to narrow time windows.
8. **Skipping deduplication:** retries inflating alert counts and skewing metrics.
9. **Overly broad, non-expiring allowlists:** creating blind spots and degrading recall.
10. **Setting severity solely by role/event name:** ignoring assets, effective privileges, and context.
11. **Lacking on-call owners/runbooks:** accurate alerts go uninvestigated, rendering the control ineffective.
12. **Uncontrolled auto-remediation:** disrupting legitimate operations or locking out response accounts.
13. **Assuming 0 alerts means safe:** missing logs, broken rules, and dead pipelines also output 0.
14. **Equating rule count with coverage:** a use case with many rules can still miss critical scenarios.
15. **Reporting PASS after testing only staging:** fails to prove production data, alert routing, and response work.
16. **Not recording rule and parser versions:** loses reproducibility after tuning.
17. **Closing findings after editing only the query:** must recheck real data, alerts, and risk remediation.
18. **Neglecting privacy:** alerts may expose tokens, personal data, or unnecessary internal information.

## 20. Key Takeaways

A **detection use case** is a verifiable commitment to detect a specific risky behavior. It requires a **clear hypothesis**, **trustworthy telemetry**, **explainable logic**, **positive and negative tests**, **an owned runbook**, **health monitoring**, and **evidence showing the system actually detects within its stated scope**.

In the `SECURITY_SECURITY_ASSURANCE` program, detection engineering is not merely generating alerts. Assurance value comes from linking **risk, security controls, real events, detection conditions, test evidence, triage operations, and remediation**. A responsible conclusion must specify which use case, which version, which protected assets, which data was verified, which conditions lack sufficient evidence, and who owns closing those gaps.
