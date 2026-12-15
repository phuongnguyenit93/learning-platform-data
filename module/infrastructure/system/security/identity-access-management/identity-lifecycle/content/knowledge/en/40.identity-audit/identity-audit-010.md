# Audit Finding Tracking in IAM: From Discrepancy Detection to Verified Closure of Residual Access

A departed employee still retains the **Cloud Administrator** role on an old cloud account. The audit system creates a high-risk **audit finding**. The IAM team sends a role revocation request, receives `200 OK` from the API, and transitions the finding to "Closed". Two days later, an auditor discovers the employee's secondary account still holds permissions via another group. The earlier report **closed the finding prematurely**: the system only checked that the revocation command was sent, without verifying **effective access** across the entire impacted scope.

In another case, a finding records a **Segregation of Duties (SoD) conflict** between vendor-modification rights and payment-approval rights. The business owner approves a 30-day exception, yet the tool treats the exception as "remediated". After 90 days, the conflicting rights remain and no one tracks the exception's expiration.

These scenarios show that **detecting discrepancies** is only the starting point. A mechanism is needed for **tracking audit findings from detection through evidence-backed resolution**, managing accountability, deadlines, risk severity, unknown states, and recurrence.

An **audit finding** in the identity management context is an **audit or control finding** indicating that permissions, identities, configurations, behaviors, or control evidence may fail to conform to **policies, audit criteria, or desired state**. **Audit finding tracking** is the activity of ingesting, normalizing, classifying, verifying, assigning ownership, managing remediation/exceptions, verifying outcomes, monitoring recurrence, and reporting risks of these findings.

This lesson belongs to the **Identity audit** chapter of the **Identity Lifecycle** module in **Identity and Access Management (IAM)**. Scope connects the **Joiner–Mover–Leaver (JML)** model with **IdP, SSO, SCIM, RBAC/ABAC, PAM/PIM, SoD, service accounts, logging, and reconciliation** to measure and reduce **residual access**.

> **Central principle:** **"Ticket created" is not "resolved". "Connector returned success" is not "revoked". "Exception accepted" is not "zero remaining risk".** An audit finding may only be closed as verified when approved criteria are met with sufficiently fresh, rightly scoped evidence from authoritative sources, or managed separately under a transparent risk-acceptance process.

## 1. What Is an Audit Finding and Why Must It Be Tracked?

In IAM, finding sources can include:

- Internal/independent audits or compliance assessments.
- **Access Review / Access Certification** campaigns.
- **Provisioning logs** and lifecycle logs.
- **Reconciliation** systems comparing IAM against live resources.
- **Segregation of Duties (SoD)** engines.
- **Orphan/dormant account** discovery.
- **Privileged access** monitoring via PAM/PIM.
- SIEM detecting out-of-process access.
- IdP, federation, SSO, or SCIM misconfigurations.
- Machine identity/certificate/secret scanning.
- Live incidents or defects confirmed during testing.

An audit finding may be a **verified discrepancy**, a **potential risk awaiting verification**, or an **evidence gap** preventing the organization from proving controls are operating.

### 1.1. Goals of Tracking

1. Never drop high-risk findings.
2. Establish **one genuinely accountable person/team** for each finding.
3. Distinguish **technical defects, process gaps, missing evidence, and approved exceptions**.
4. Prioritize by real risk, not merely alert volume.
5. Track deadlines and escalations when remediation lags.
6. Preserve change history, evidence, and decision-makers.
7. Verify **effective access** is accurate post-remediation.
8. Detect recurrence or fragile remediation.
9. Supply trustworthy reporting to security, audit, management, and system owners.
10. Reduce how long unapproved access persists across JML.

### 1.2. How Findings Differ from Incidents, Tickets, and Alerts

| Concept | Meaning | Example |
|---|---|---|
| **Audit finding** | A deficiency/discrepancy/risk point with criteria and evidence. | Leaver retains direct SaaS access. |
| **Alert** | Signal needing investigation, possibly not yet a finding. | "Account disabled yet API requests persist". |
| **Security incident** | Security event requiring response per procedure. | Credential leaked and abused. |
| **Remediation ticket** | Fix task with owner, deadline, and execution steps. | Remove direct role, revoke tokens, fix connector. |
| **Risk exception** | Conditional, time-bound acceptance of a discrepancy. | SoD conflict permitted for 14 days with compensating controls. |
| **Audit observation** | Observation/fact at inspection time. | Target role has ACTIVE status. |
| **Control deficiency** | Missing or ineffectively operating control. | No process to revoke local accounts. |
| **Reconciliation mismatch** | Desired state differs from observed/effective state. | IAM requires access ABSENT yet target shows PRESENT. |

An unverified alert **is not automatically a violation**. Conversely, a finding may need to trigger **incident response immediately**, rather than waiting in routine ticket queues.

## 2. Common Audit Findings in Identity Lifecycle

### 2.1. By Identity Lifecycle

| Category | Example Finding | Risk |
|---|---|---|
| **Joiner** | Account active before start date; access granted without approval. | Unauthorized early access. |
| **Mover** | Old groups/roles unremoved; SoD conflict upon department transfer. | Privilege creep and toxic combinations. |
| **Leaver** | Accounts, tokens, sessions, or roles remain usable post-termination. | High-risk residual access. |
| **Rehire** | Account restored carrying inappropriate historical permissions. | Legacy privileges. |
| **Contractor expiry** | Third-party account stays active past contract end. | Expired-term access. |
| **Identity proofing** | Multiple accounts linked to wrong person, duplicate identities. | Misassigned access or audit attribution. |

### 2.2. By Control Type

- **Access governance:** ownerless roles, missing approvals, missing recertification.
- **Least privilege:** standing admins, overly broad roles, unneeded roles.
- **SoD:** one person simultaneously holding conflicting capabilities.
- **Authentication:** missing MFA per policy, weak credentials, unsafe account recovery.
- **SSO/federation:** app local login bypass, flawed issuer/audience/trust.
- **Provisioning:** SCIM connector mis-mapping, retries creating duplicate grants.
- **Privileged access:** PAM/JIT TTL expired yet target retains roles.
- **Session management:** sessions/tokens stay usable post-Leaver or revocation.
- **Machine identity:** ownerless service principals, expired or leaked keys/certificates.
- **Audit/logging:** missing logs, altered logs, broken links from decisions to targets.
- **Reconciliation:** missing target readbacks, stale state data.
- **Segmentation/tenant:** roles impacting beyond approved tenants/projects.

### 2.3. One Finding Can Have Multiple Impact Layers

For example, a Leaver discovered holding `Global Administrator` on cloud tenant A:

- **Root cause:** SCIM connector only disables the IdP account, not managing direct cloud roles.
- **Exposure:** privileged access continues ALLOWing via an alternate auth path.
- **Control deficiency:** inventory does not track secondary admin accounts.
- **Detection gap:** review program skips direct grants.
- **Impact scope:** tenant A, administrative resources inside the tenant.

Do not spawn five isolated duplicate tickets losing the **cause – evidence – remediation relationship**. You can maintain one primary finding with remediation tasks, or explicitly linked findings depending on your governance model.

## 3. Lifecycle of Tracking an Audit Finding

### 3.1. Stages

1. **Detect:** tool or auditor records a signal.
2. **Register:** generate finding ID, criteria, subject, and source.
3. **Triage:** verify evidence, assess impact, spot duplicates/false positives.
4. **Classify & prioritize:** assign risk category, severity, deadlines.
5. **Assign:** designate accountable owner and remediation team.
6. **Contain if needed:** block active risks before fixing root causes.
7. **Plan remediation:** root cause, approach, dependent tasks, and verification criteria.
8. **Execute:** fix accounts/roles/policies/connectors or implement compensating controls.
9. **Verify:** read back targets, test effective access, and check audit evidence.
10. **Close or exception:** close as verified or manage exceptions/risks transparently.
11. **Monitor recurrence:** detect reappearing access/discrepancies.
12. **Learn:** update policies, connectors, or controls to prevent repeats.

### 3.2. State Diagram

```mermaid
stateDiagram-v2
    [*] --> DETECTED
    DETECTED --> TRIAGING
    TRIAGING --> VALIDATED
    TRIAGING --> FALSE_POSITIVE: Evidence disproves signal
    TRIAGING --> DUPLICATE: Linked to existing finding
    TRIAGING --> NEEDS_EVIDENCE: Observation incomplete
    NEEDS_EVIDENCE --> TRIAGING
    VALIDATED --> ASSIGNED
    ASSIGNED --> IN_REMEDIATION
    IN_REMEDIATION --> PENDING_VERIFICATION
    PENDING_VERIFICATION --> VERIFIED_CLOSED: Independent evidence PASS
    PENDING_VERIFICATION --> IN_REMEDIATION: Failed verification
    ASSIGNED --> RISK_ACCEPTANCE_PENDING
    RISK_ACCEPTANCE_PENDING --> EXCEPTION_ACTIVE: Approved with controls
    EXCEPTION_ACTIVE --> IN_REMEDIATION: Expired or review due
    EXCEPTION_ACTIVE --> PENDING_VERIFICATION: Remediated
    VERIFIED_CLOSED --> REOPENED: Recurrence / incorrect closure
    REOPENED --> TRIAGING
    FALSE_POSITIVE --> [*]
    DUPLICATE --> [*]
    VERIFIED_CLOSED --> [*]
```

This is a reference state machine. Tools need not share identical names, yet must avoid using a single `closed=true` flag for **fixed, rejected, duplicate, and risk-accepted**.

### 3.3. Status and Minimum Evidence Table

| Status | Meaning | Required Evidence |
|---|---|---|
| `DETECTED` | Initial signal/observation exists. | Rule/source, observedAt, entity, target. |
| `TRIAGING` | Under verification. | Handler, test plan, evidence refs. |
| `VALIDATED` | Discrepancy confirmed. | Control criterion, actual state, impact. |
| `ASSIGNED` | Responsibility assigned. | Owner/team, due date, priority. |
| `IN_REMEDIATION` | Fix underway. | Tasks, change approvals, action logs. |
| `PENDING_VERIFICATION` | Reported fixed yet unverified. | Target readback needed. |
| `VERIFIED_CLOSED` | Met closure criteria with evidence. | Independent verification, timestamp, scope. |
| `EXCEPTION_ACTIVE` | Unexpired risk acceptance active. | Risk owner, justification, TTL, compensating controls. |
| `NEEDS_EVIDENCE` | Insufficient data to conclude. | Coverage gap and collection plan. |
| `FALSE_POSITIVE` | Signal disproven by evidence. | Reason, rule correction, reviewer. |
| `DUPLICATE` | Duplicates existing finding. | Link to primary finding. |
| `REOPENED` | Issue recurred or closure was flawed. | New evidence, prior closure reference. |

### 3.4. Separating Finding Lifecycle from Remediation Tasks

One finding can contain multiple tasks:

```text
Finding F-100: Leaver still privileged
  Task T1: Disable auxiliary cloud account       VERIFIED
  Task T2: Remove direct Global Admin role        VERIFIED
  Task T3: Revoke active sessions and tokens      UNKNOWN
  Task T4: Fix IAM/SCIM mapping root cause        IN_PROGRESS
  Task T5: Reconcile access on all scoped tenants PENDING

Finding F-100 overall:
  PENDING_VERIFICATION / OPEN
```

Even if the first three tasks are marked "done", do not close the finding while **mandatory access and root-cause criteria** remain unmet.

## 4. Accountability Model: Actor, Owner, Verifier, and Risk Acceptor

### 4.1. Roles in Tracking

| Role | Duties | Should Never Self-Perform |
|---|---|---|
| **Finding reporter** | Submits initial observation and evidence. | Self-deleting findings without review. |
| **Triage analyst** | Verifies, filters duplicates/false positives. | Editing raw evidence to lower severity. |
| **Accountable owner** | Accountable for final resolution. | Passing blame to connectors without tracking. |
| **Remediation implementer** | Applies target changes. | Self-marking independent verification when banned by SoD. |
| **Target/application owner** | Verifies actual config/roles. | Self-approving exceptions outside authority. |
| **IAM/IGA owner** | Fixes policies, connectors, identity mappings. | Ignoring targets outside IdP. |
| **Security/risk owner** | Rates severity, approves authorized exceptions. | Accepting risks without TTL/controls. |
| **Independent verifier** | Reads back targets and verifies criteria. | Trusting `SUCCESS` labels in tickets alone. |
| **Auditor** | Evaluates evidence and control efficacy. | Executing remediation violating audit independence. |
| **Escalation manager** | Decides priority when overdue. | Closing findings just to polish KPIs. |

### 4.2. Accountability Should Not Depend on One Individual

Someone may transfer teams, go on leave, or become a Leaver. Finding trackers require:

- Active accountable teams with authority to act.
- Primary/backup owners.
- Escalation chains.
- Timestamped and justified ownership transfer events.
- Zero orphan findings when an owner leaves.
- SoD checks when fix implementer and verifier share the same identity.
- Notifications sent to authorized task management systems.

### 4.3. Identity in Audits Is Not Just Email

One person may use:

```text
humanId: person-1045
requestAccount: lan@example.invalid
adminAccount: adm-lan
cloudAccount: cloud-lan
externalTenantAccount: ext-lan
```

When a finding says "Lan's admin account is still active", there must be **authoritative evidence linking account → stable human ID**. Emails can change or be reused and must not be unique keys.

For workloads, the detected subject may be **servicePrincipalId/workloadId**, while accountability rests with an **owner team**, not an assumed individual employee account.

## 5. Normalizing Finding Records and Mandatory Information

### 5.1. Suggested Data Structure

| Group | Fields | Rationale |
|---|---|---|
| Identification | `findingId`, `schemaVersion`. | Unique, traceable across edits. |
| Classification | `findingType`, `controlId`, `ruleVersion`. | Ties to audit criteria. |
| Source | `detectorId`, `sourceSystem`, `sourceEventId`. | Traces provenance. |
| Subject | `humanId`/`workloadId`, `accountId`. | Identifies who/what is affected. |
| Resource | `targetSystemId`, `tenantId`, `resourceScope`. | Bounds permissions/impact. |
| Evidence | `evidenceRefs`, `observedState`, `desiredState`. | Supports verification. |
| Risk | `severity`, `riskReason`, `businessImpact`. | Enables right prioritization. |
| Accountability | `accountableOwner`, `remediationTeam`, `verifierId`. | Prevents orphaned work. |
| Time | `detectedAt`, `effectiveAt`, `dueAt`, `verifiedAt`. | Measures lag/SLA. |
| Status | `status`, `statusReason`, `revision`. | Tracks transitions. |
| Remediation | `taskIds`, `changeIds`, `targetReadbackRefs`. | Links work to outcomes. |
| Exception | `riskAcceptanceId`, `expiresAt`, `compensatingControls`. | Prevents hiding residuals. |
| Correlation | `jmlEventId`, `provisioningJobId`, `reviewItemId`. | Connects lifecycle and decisions. |
| Coverage | `verificationScope`, `unknownPaths`. | Prevents overclaiming. |

### 5.2. Sample JSON — Finding for Leaver Retaining Admin Role

```json
{
  "schemaVersion": 2,
  "findingId": "IAM-AUD-2026-0187",
  "findingType": "LEAVER_PRIVILEGED_ACCESS_RESIDUAL",
  "controlId": "IAM-JML-REVOCATION-01",
  "controlVersion": "v5",
  "source": {
    "detectorId": "reconciliation-cloud-privilege",
    "sourceEventId": "recon-event-7021",
    "observedAt": "2026-12-01T09:05:00+07:00"
  },
  "subject": {
    "identityType": "HUMAN",
    "humanId": "person-1045",
    "accountRefs": ["cloud-admin-1045"]
  },
  "target": {
    "systemId": "cloud-tenant-a",
    "tenantId": "tenant-a",
    "entitlementId": "global-admin",
    "resourceScope": "tenant-a"
  },
  "lifecycle": {
    "eventType": "LEAVER",
    "effectiveAt": "2026-12-01T09:00:00+07:00",
    "sourceVersion": 75
  },
  "desiredState": "ABSENT",
  "observedState": "PRESENT",
  "effectiveAccess": "UNKNOWN",
  "risk": {
    "severity": "HIGH",
    "reason": "Privileged role remains after termination"
  },
  "status": "VALIDATED",
  "accountableOwner": "cloud-security-team",
  "remediationTeam": "cloud-iam-operations",
  "dueAt": "2026-12-01T10:00:00+07:00",
  "evidenceRefs": [
    "evidence/recon/7021",
    "evidence/hris/leaver/person-1045/v75"
  ],
  "verificationScope": ["cloud-tenant-a/global-admin"],
  "unknownPaths": ["cloud-tenant-a/existing-session"]
}
```

This is **synthetic learning data**. `HIGH` severity and the 10:00 due time are illustrative, not mandatory SLAs. `effectiveAccess=UNKNOWN` means the assignment was observed yet **it is unproven whether actions currently ALLOW**—never mark VERIFIED before testing.

### 5.3. Identifiers Must Support Structural Changes

Never rely directly on display names like `FinanceAdmin` to equate roles across systems. Record:

- Target-specific entitlement IDs and resource scopes.
- Role/group sources: direct, nested, inherited, eligible, active.
- Version of role-capability mappings when checking SoD.
- Stable identity bindings and source authority.
- Latest desired/observed timestamps.

A finding saying "Finance group still exists" does not equal "capability `payment.approve` still ALLOWs" unless supported by mapping/PEP evidence.

## 6. Classification, Severity Rating, and Prioritization

### 6.1. Severity Must Reflect Risk, Not Just Rule Names

Attributes to weigh:

- **Impact:** what actions could occur (reading PII, approving payments, creating admins).
- **Privilege level:** standard user, privileged, break-glass, cloud root-like.
- **Exposure:** internet-facing, internal, sensitive tenant, production.
- **Reachability:** is the permission actually usable, and what steps are needed?
- **Exploit likelihood:** do MFA/device/policy/session controls persist?
- **Identity state:** ACTIVE, Mover, Leaver, LOST, UNKNOWN.
- **Duration:** how long the discrepancy persisted.
- **Breadth:** how many identities/targets are affected.
- **Compensating controls:** are detective/preventive controls still working?
- **Evidence confidence:** fresh/multi-sourced data or UNKNOWN?
- **Regulatory/business impact:** applicable internal and sector obligations.

### 6.2. Illustrative Risk Model

```text
risk = severity_of_impact
       x likelihood_with_current_controls
       x exposure_adjustment

priority = risk
           + active_exploitation_or_incident_flag
           + JML_or_privileged_criticality
           + age_and_due_date
```

This is a **qualitative expression**, not a validated scoring formula. Organizations may use risk matrices, CVSS-like factors, or custom methods, provided rules/owners/thresholds are published and versioned.

### 6.3. Suggested Priority Matrix

| Scenario | Relative Priority | Rationale |
|---|---|---|
| Leaver retains active cloud admin with access path. | Very high. | High privilege without remaining authority. |
| Lost admin device still holds trusted tokens/certificates. | Very high. | Credential/device compromise risk. |
| Mover holds toxic SoD combination in payment system. | High. | Ability to manipulate transactions. |
| Standard account lacks approver with no sensitive entitlements. | Depends on assessment. | Governance gap needing triage. |
| Finding lacks target evidence due to connector outage. | Can be high for sensitive access. | UNKNOWN does not mean safe. |
| Inventory group name differs from target display name. | Low if permissions unaffected. | Data quality, not automatically a privilege breach. |

**Never automatically treat every UNKNOWN finding as LOW.** If root-like Leaver permissions cannot be observed, missing evidence itself can represent high risk.

### 6.4. Severity Does Not Turn "Closed" Thanks to a Ticket

If remediation teams opened a ticket, the risk level may stay unchanged. Lower severity/risk only upon **evidence of reduced impact or genuinely operating compensating controls**, keeping an audit trail of re-ratings.

## 7. SLAs, Deadlines, and Tracking Clocks

### 7.1. Distinct Timestamps

| Milestone | Meaning |
|---|---|
| `firstObservedAt` | First actual detection (if known). |
| `detectedAt` | When the system created the finding. |
| `triagedAt` | When verified/classified. |
| `assignedAt` | When assigned to an owner. |
| `lifecycleEffectiveAt` | When JML took effect. |
| `remediationStartedAt` | Changes initiated. |
| `targetAcknowledgedAt` | Target received command. |
| `targetObservedAt` | Target read back. |
| `effectiveDeniedAt` | Evidence action was blocked. |
| `verifiedAt` | Independent verifier confirmed. |
| `closedAt` | Finding formally closed. |
| `exceptionExpiresAt` | When approved exception ends. |

Never substitute `closedAt - detectedAt` for **how long access remained effective post-Leaver**, as findings may be detected late or closed after access was already blocked.

### 7.2. Timeline Example

```text
09:00  HRIS Leaver effective
09:03  IAM requests privileged grant revocation
09:04  Connector receives 204/ACK
09:05  Audit finding detects target still holds role
09:07  Remediation owner starts working
09:12  Target role ABSENT on readback
09:15  Session/API test on approved path returns DENY
09:18  Independent verifier signs off verification
09:20  Finding VERIFIED_CLOSED
```

Multiple KPIs can be derived from this timeline:

- HRIS effective → detection: 5 minutes.
- Finding detected → target role absent: 7 minutes.
- Lifecycle effective → effective deny observed: 15 minutes.
- Finding detected → verified closure: 13 minutes.

Numbers are illustrative. Systems must select **trusted time sources** and disclose measurement limits when target logs lag.

### 7.3. SLAs Do Not Allow Endless Self-Extensions

When overdue:

1. Record `SLA_BREACHED` or equivalent status.
2. Escalate per severity/risk owner.
3. Apply containment where feasible.
4. Update delay reasons, blockers, and plans.
5. Never alter `detectedAt` to reset the clock.
6. For deadline extensions, record **who approved, reason, old and new dates**.
7. Continue tracking lingering access/risk.

SLA countdowns should not pause upon owner reassignment or ticket swaps while risk persists, unless transparently permitted by policy and audited.

## 8. Evidence: Must Be Fresh, Trustworthy, and Rightly Scoped

### 8.1. Evidence Ladder

A revocation finding can carry different tiers of evidence:

| Tier | Example | What Does It Prove? |
|---|---|---|
| **Decision evidence** | Reviewer selects REVOKE; HRIS Leaver effective. | Request/condition to revoke exists. |
| **Command evidence** | IAM sends SCIM PATCH, PAM revoke. | Command was dispatched. |
| **API ACK evidence** | Target returns 204 or operation ID. | Request accepted per API semantics. |
| **Observed target state** | GET target sees role ABSENT. | Target now reports role removed. |
| **Effective access evidence** | Authorized test: action no longer ALLOWs. | Tested access path is blocked. |
| **Coverage evidence** | List of checked and unchecked systems/roles/sessions. | Boundaries of the conclusion. |

A `200 OK` is typically insufficient to mark **VERIFIED_CLOSED** when the goal is ensuring access is no longer usable.

### 8.2. Evidence Must Have Provenance

Each evidence ref should specify:

- Originating system and trustworthiness.
- Executing actor/collector.
- CollectedAt, observedAt, effectiveAt if applicable.
- Target/tenant/identity/entitlement scope.
- Query/method used and policy version.
- Correlation ID linking to finding and remediation job.
- Integrity/retention metadata when required.
- Freshness and API limitations.
- Sensitive-data classification and access controls.

### 8.3. Effective-Access Evidence Needs Safe Design

Never use a real Leaver's account to log into production to "see if it still works". Instead use:

- Target-side authorization/readback APIs.
- Reliable audits showing actions still ALLOWing or now DENYing.
- Approved controlled test principals/resources.
- Admin console queries of active sessions/grants/token states.
- Session revocation confirmations with vendor-supported semantics.
- Multi-source reconciliation.

When direct verification is impossible, mark **UNKNOWN_COVERAGE** and apply suitable risk controls rather than asserting access is gone.

### 8.4. Stale Evidence Cannot Close Fresh Findings

If readback showed role `ABSENT` at 09:10 yet a stale job could re-grant it at 09:11, closure at 09:30 must weigh:

- Desired-version/current lifecycle state.
- Events between readback and closure.
- Freshness window policies.
- Retry queues and deferred operations.
- Post-stabilization reconciliation.

An old console screenshot does not prove state at closure time.

## 9. Triaging Findings: Verifying Discrepancies Before Acting

### 9.1. Triage Checklist

1. Which rule/source emitted the finding?
2. What are the control criterion and desired state?
3. Does subject/entity match the exact identity?
4. Which tenant/environment does the target account belong to?
5. Is the role direct, inherited, nested, or eligible?
6. Is the observation still fresh?
7. Is there a valid approved exception?
8. Are JML source events pending effective time?
9. Is active privileged access exposed requiring immediate containment?
10. Are similar findings already open?
11. Can target state/effective access be safely verified?
12. Is this a false positive, violation, or UNKNOWN?

### 9.2. Example False Positive Not to Delete Outright

A rule detects accounts with "no logins in 90 days". A disaster-recovery service account is intentionally used only during incidents, with an owner and compliant credential rotation.

The initial finding may be **potential dormant account**. Triage verifies purpose and exceptions, adjusting rule/exception scope accordingly. Never delete original logs or mark the account "used" to polish dashboards.

### 9.3. Wrong Identity Correlation

```text
Old email: employee-old@example.invalid
New email: employee-new@example.invalid

Same or different underlying human?
```

Without trustworthy stable identity bindings, never merge two accounts solely by similar emails or names. Record **IDENTITY_MAPPING_UNRESOLVED** if evidence is insufficient; mis-linking can cause wrongful revocations or missed Leavers.

### 9.4. Duplicates Do Not Mean Deleting Evidence

Two scanners might both spot a Leaver's direct admin role. Link them under one primary finding while retaining both evidence sources; **never erase traces**. If two findings have different tenant/resource scopes, they may not be duplicates despite sharing human ID and role name.

## 10. Creating Verifiable Remediation Plans

### 10.1. Plan Components

- Known root cause or hypotheses to test.
- Specific desired target state.
- Scope across accounts/roles/tenants/resources/sessions/tokens.
- Actions and dependencies.
- Executing team and operational permissions.
- Change approvals if required by policy.
- Interim containment while risk remains active.
- Rollback/recovery plan if changes break operations.
- Test/readback methods and **acceptance criteria**.
- Due dates and escalations.
- Recurrence prevention (connectors, policies, inventories, monitoring).

### 10.2. Fixing Symptoms vs. Fixing Root Causes

Example of a Leaver retaining a local SaaS account:

| Measure | Type | Significance |
|---|---|---|
| Disable account and revoke tokens. | Containment/direct remediation. | Cuts current access. |
| Remove direct role in SaaS. | Direct remediation. | Eliminates residual privilege. |
| Fix SCIM connector mapping. | Root-cause correction. | Prevents future Leavers from being missed. |
| Build reconciliation job for local accounts. | Detective control. | Catches new occurrences. |
| Add risk-based Access Reviews. | Governance control. | Confirms owners and access needs. |
| Re-test JML workflows. | Verification/prevention. | Proves fixes actually work. |

Manually fixing one account without fixing the connector ensures the finding **recurs on every Leaver**.

### 10.3. Avoid Unplanned Production Edits

For high-risk identities/roles, remediation can cause admin lockouts or service outages. Plans must assess:

- Dependencies and fallback/break-glass paths.
- Risk-appropriate change windows.
- Approvers/observers.
- Backup owners/service principals.
- Stop conditions.
- Readback and rollback.
- Never letting someone self-grant rights bypassing SoD during fixes.

**Blocking wrong access** remains security priority, yet execution needs authority and safeguards against breaking recovery capabilities.

## 11. Closing Findings: Criteria and Independent Verification

### 11.1. Closure Criteria Must Be Predefined

A **Leaver still Global Admin** finding might require:

1. HRIS/source state remains `TERMINATED`.
2. Target admin account/role matches desired state.
3. No alternate role/group/direct grant paths exist in verification scope.
4. Related tokens/credentials/sessions handled per policy.
5. Sufficiently fresh target readback.
6. Authorization outcome aligns with target-supported assurance.
7. No stale provisioning jobs capable of re-granting access.
8. Audit links decision/command/observation cleanly.
9. Independent verifier confirms and documents limitations.
10. Systemic root-cause fix/retest or separate tracked plan per governance policy.

An organization may allow **closing the immediate access finding** post-containment while opening a **separate connector-defect finding**, provided scope and links are transparent rather than pretending the root cause vanished.

### 11.2. Items Not Accepted as Complete Closure Evidence

- "Sent reminder email to owner."
- "Ticket moved to Done."
- "Connector returned 204."
- "PAM UI displays Expired."
- "IdP account Disabled."
- "User stated they no longer need access."
- "No new logins observed in 7 days."
- "Zero SIEM events."
- "Exception approved."
- "One screenshot lacking clear timestamp/target."

These can be **partial** evidence, yet fail to prove effective access was handled across all paths requiring checks.

### 11.3. Independent Verification and SoD

When fix implementers could alter logs/roles themselves, separate verification roles using:

- Read-only verifier accounts.
- Separate audit/reconciliation services.
- Independent reviewers.
- Tamper-evident evidence stores.
- Approval bindings tied to finding ID and version.

If a small organization cannot segregate every role, use **approved exceptions/post-review workflows** signed by the risk owner rather than pretending independent SoD exists.

### 11.4. Reopening When Access Reappears

```text
Finding F-100:
  10:00 Target role ABSENT, VERIFIED_CLOSED
  11:00 Stale provisioning event reapplies role
  11:05 Reconciliation finds role PRESENT
  11:06 Finding REOPENED, evidence linked to prior closure
```

Preserve **the old closure, the new detection, and the root cause**, never erasing closure timestamps. If policy classifies it as a new recurrence, open a new finding linked to a recurrence group.

## 12. Risk Exceptions and Compensating Controls

### 12.1. Exception Is Not Remediation

A business owner may temporarily accept access because a legacy app lacks fast revocation. In that case:

- Discrepancy may still persist.
- Risk continues to be tracked.
- Authorized approver sign-off is required.
- Explicit expiration, scope, and conditions exist.
- Genuinely operating compensating controls exist.
- Change or re-evaluation plan exists.
- Reported separately from closed-remediated findings.

### 12.2. Exception Data Fields

```yaml
exceptionId: IAM-EX-2026-0044
relatedFindingId: IAM-AUD-2026-0187
status: ACTIVE
riskOwner: finance-risk-officer
scope:
  targetSystem: legacy-finance
  entitlement: invoice-approver
  legalEntity: VN01
justification: "Temporary dual-operation during audited migration"
approvedAt: "2026-12-01T09:00:00+07:00"
expiresAt: "2026-12-15T09:00:00+07:00"
compensatingControls:
  - independent-transaction-review
  - alert-on-privileged-action
  - restrict-source-network
reviewOwner: iam-risk-team
remediationPlanRef: IAM-CHANGE-2026-122
```

This is an example schema only. **An effective exception requires evidence of compensating controls**, not just text saying "monitor closely".

### 12.3. When Exceptions Expire

- Never auto-convert findings to VERIFIED_CLOSED.
- Reopen/route back to remediation per policy.
- Reassess risk and actual access.
- Send pre/post-expiry escalations.
- Block or restrict access if mandated by policy.
- Renew only via a **new approval workflow**, preserving old history.
- Never auto-renew merely because a ticket still reads Done.

### 12.4. SoD Exceptions Are Especially Sensitive

For **Segregation of Duties**, distinguish:

- **Static SoD conflict:** two permissions assigned simultaneously.
- **Dynamic SoD violation:** same person activates/acts in conflicting sessions or transactions.
- **Transaction-level conflict:** one person performs both prohibited business steps.
- **Potential conflict:** role mapping shows potential conflict without action evidence yet.
- **Approved exception:** conflict permitted temporarily with controls.

Never mark a static violation "no violation" merely because no unauthorized transaction occurred yet.

## 13. Tracking Findings Across Joiner–Mover–Leaver

### 13.1. Joiner

Common findings:

- Account enabled prior to effective start date.
- Access approval missing.
- Birthright role provisioned for wrong department.
- Identity proofing incomplete.
- Groups/roles outside the role catalog.
- Missing valid manager/owner.
- Account created in wrong tenant.

Tracking must connect **HRIS start date → approved entitlements → provisioning job → target readback → effective access**. Verifying only that the account was created leaves "wrong permissions granted" unresolved.

### 13.2. Mover

Findings:

- Old department permissions linger.
- New access granted before removing conflicting SoD rights.
- App local roles out of sync.
- Tokens/sessions retain old roles.
- Managed resource ownership un-transferred.
- Direct admin assignments unreviewed.
- Groups re-granted by stale events.

Tracking objectives must cover both **revocation of old access** and **accurate granting of new access**, including any window where both sets overlapped.

### 13.3. Leaver

Findings:

- IdP/directory account remains ACTIVE.
- SaaS local account or direct role unremoved.
- PAM/PIM eligible/active role remains.
- Session/refresh token unhandled.
- API keys/service credentials still usable by former employee.
- Break-glass custody un-handed over.
- Secondary admin account unlinked to human identity.
- Connector failed while dashboard stayed green.
- Missing readbacks/coverage from critical targets.

**High-risk Leaver findings must not wait for idle timeouts or the next Access Review cycle** to begin containment.

### 13.4. Rehire and Contractor Expiry

When a former employee returns:

- Never auto-reopen historical permissions just for matching emails.
- Verify identity binding, employment version, and new approvals.
- Link past findings if sharing root cause.
- Provision new access strictly from current desired state.
- Block sessions/credentials issued under prior contracts.

Contractor expiry must be treated like a lifecycle event effective at contract end, regardless of whether the person still logs in.

### 13.5. Late Events and Versioning

```text
HRIS version 61: ACTIVE, team=procurement
HRIS version 62: ACTIVE, team=finance
HRIS version 63: TERMINATED

Connector already processed version 63.
A delayed version 62 job arrives:
  -> must not regrant Finance role
  -> log STALE_EVENT_REJECTED
  -> audit finding checks retry source if actions still ALLOW
```

Finding trackers need `sourceVersion`, `effectiveAt`, and job references; if bugs recur from stale events, remediation means not just manually removing roles but **fixing idempotency/ordering logic**.

## 14. IdP, SSO, and SCIM in Handling Audit Findings

### 14.1. IdP/SSO Is One Layer of Evidence

IdP may report user disabled, yet:

- SaaS apps hold independent local accounts.
- SAML/OIDC SPs/RPs hold local sessions.
- OAuth access tokens retain TTL.
- Refresh tokens persist per issuer policy.
- Cloud resources hold direct IAM policies.
- Break-glass/admin accounts bypass standard IdP paths.

Finding closure must **specify which layers were verified**. "IdP disabled" does not equal "all SaaS targets DENY".

### 14.2. SCIM and the Difference Between ACK and State

SCIM can support User/Group provisioning such as:

- `POST /Users` creates accounts.
- `PATCH /Users/{id}` updates attributes like `active` depending on target.
- `PATCH /Groups/{id}` updates memberships.
- `GET /Users/{id}`, `GET /Groups/{id}` for readback where supported.

However:

- `204 No Content` reflects only that operation's API semantics.
- Targets may process asynchronously.
- SCIM groups do not map 1:1 to all SaaS roles.
- Direct grants may sit outside the connector.
- SCIM does not revoke sessions/tokens by default.
- Target APIs can face rate limits or permission errors.

### 14.3. Findings from Connector Coverage Gaps

Example:

```text
Desired:
  procurement-role = ABSENT

SCIM:
  group membership = REMOVED, ACK/READBACK VERIFIED

SaaS:
  direct role procurement-admin = PRESENT
  session/token state = UNKNOWN

Finding:
  Residual direct role + insufficient token coverage
```

Do not blame only "the SCIM protocol". Root cause is usually **connector scope/mapping or governance**. If targets lack sufficient APIs, apply manual controls/compensating processes and record limitations.

### 14.4. Cross-System Audit Correlation

A finding should link:

```text
HRIS_EVENT
  -> IAM_POLICY_DECISION
  -> ACCESS_REQUEST / APPROVAL
  -> PROVISIONING_JOB
  -> CONNECTOR_ATTEMPT
  -> TARGET_RESPONSE
  -> TARGET_OBSERVATION
  -> EFFECTIVE_ACCESS_VERIFICATION
  -> FINDING_STATUS_CHANGE
```

Across arrows, store **correlation IDs, causation IDs, or stable references**, rather than relying solely on manual time-window searches.

## 15. RBAC/ABAC, SoD, and Computing Effective Access

### 15.1. RBAC Can Cause Discrepancies via Inheritance Paths

Access can come from:

- Direct roles.
- Group memberships.
- Nested groups.
- Parent organizations/projects.
- Delegated roles.
- Eligible/active privileges.
- Resource-specific ACLs.
- Service principals or policy attachments.
- Local accounts outside IdP.

A `REMOVE_ROLE_DONE` finding addresses only one edge in the **access graph**. If capabilities remain via other paths, residual risk persists.

### 15.2. ABAC and Stale Data

ABAC evaluates department, manager, lifecycle state, tenant, device posture, resource classification, or time. Discrepancies include:

- Department updated in HRIS yet PDP cache stays stale.
- Sessions carry pre-Mover claims.
- Resource classification changed without policy re-evaluation.
- Leaver still ALLOWed due to caching.
- Device LOST yet API omits device state checks.

Findings must capture **policy input versions, freshness, and PEP decision evidence**, not just a role label.

### 15.3. SoD Findings Require a Capability Model

Example:

```text
Capability 1: vendor.bank-account.modify
Capability 2: payment.release

Policy:
  same personId and legalEntity = VN01
  must not hold or activate both per rule
```

During triage, distinguish:

- **Potential/static conflict:** both permissions exist.
- **Dynamic conflict:** both activated against policy.
- **Confirmed transaction violation:** prohibited business act occurred.
- **Unknown:** lacking mappings or sufficient transaction logs.

Severity/closure criteria should not lump these three together.

### 15.4. Criteria for Closing SoD Findings

Resolution approaches:

1. Remove one entitlement and verify effective rights.
2. Adjust workflows/approvals to prevent using both capabilities.
3. Split duties across people and update governance.
4. Enable evidenced independent review/dual control if exceptions are permitted.
5. Enforce transaction blocks at PEP if group removal alone is insufficient.
6. Re-check SoD post-Mover/reconciliation to prevent conflict reappearance.

Never close a finding merely because group names changed while **actual capabilities** still conflict.

## 16. PAM/PIM, Emergency Access, and Privileged Findings

### 16.1. Privileged Access Has Multiple Layers

| Layer | Example | Required Verification |
|---|---|---|
| Eligibility | User can request Global Admin. | PIM eligible role removed when needed. |
| Activation | Temporary Global Admin active. | TTL/activation state at target. |
| Broker session | RDP/SSH/console via PAM. | Session terminated or controlled. |
| Target-local role | Direct local admin/cloud role. | Target readback. |
| Credential | Passwords, keys, API tokens. | Rotation/revocation per supported mechanism. |
| Resource action | Permission to run API/admin operations. | Authorization outcome in scope. |

PAM portal reporting `CLOSED` **does not guarantee target SSH sessions closed**.

### 16.2. Emergency/Break-Glass Findings

Common findings:

- Ownerless emergency account.
- Single operator can unlock credentials and delete audits.
- Break-glass login triggers no alerts.
- Used credentials unrotated/unresealed.
- Global admin privileges linger post-incident.
- Recovery path depends on currently broken IdP/PAM.
- Recovery accounts of departed Leavers un-handed over.

When tracking, distinguish **availability gaps** (unable to recover when needed) from **security gaps** (abuse or residual access). Tests must cover both, while remediation and severity may differ.

### 16.3. High-Risk Audit Findings Need Containment

When a Leaver retains privileged access or secrets leak, do not wait for routine reporting cycles:

- Escalate to security/incident response when appropriate.
- Block grants, sessions, and credentials with proper authority.
- Preserve evidence for investigation.
- Check impacted systems/tenants.
- Track systemic root-cause fixes.
- Avoid risky production edits without runbooks.

## 17. Machine Identities, Service Accounts, and Ownership Findings

### 17.1. Differs from Human Lifecycles

A **service account/workload identity** usually lacks an HRIS employment record. It requires:

- Stable workload/service principal ID.
- Owner team and technical custodian.
- Business purpose and environment.
- Credential/certificate/key references and expiry.
- IAM roles/scopes/audiences.
- Deployment sources/pipelines.
- Last-used and decommission status.
- Review/rotation schedules.

### 17.2. Common Findings

- Ownerless service principal.
- Access keys unrotated per policy.
- Expired credentials still relied on by dependent apps (availability risk).
- Overly broad roles or cross-tenant scope.
- Keys used from improper environments.
- Revoked device/IoT certificates still ALLOWed by targets.
- Decommissioned workloads retaining tokens/roles.
- Service credential creator Leaver without owner handover.
- Shared credentials lacking attribution.
- CI/CD bots holding rights to alter audits and self-grant privileges.

### 17.3. Owner Leaver Does Not Mean Deleting Service Accounts Immediately

Proper workflow:

1. Revoke the Leaver's personal access.
2. Find service accounts they managed or whose secrets they read.
3. Transfer ownership to an accountable team.
4. Assess rotation/reissuance if secrets may have been exposed.
5. Narrow scope and audit.
6. Decommission workloads only when business owners confirm zero remaining need.
7. Reconcile target states and usable credentials.
8. Close findings per verification criteria.

Blindly deleting DR/backup accounts because their creator departed can destroy recovery capabilities.

### 17.4. Credential Rotation Must Check Targets

Vault logging `ROTATED` is only a credential-management event. If targets keep accepting old private keys/API keys, the finding is not verified resolved. Use readbacks or negative tests in authorized environments; never put real secrets in logs/tickets.

## 18. Audit Trail of the Audit Finding Itself

Finding tracking also creates sensitive decisions: who lowered severity, shifted deadlines, dismissed findings, or approved closures. **The finding tracker's log** must serve as separate evidence, not merely updating a single current-status row.

### 18.1. Events to Record

- `FINDING_DETECTED`: detector/source, rule, scope, and initial evidence.
- `FINDING_REGISTERED`: finding ID, correlation, dedup key.
- `FINDING_TRIAGE_STARTED`: analyst, timestamp, work item.
- `FINDING_VALIDATED`: evidence and control criteria confirmed.
- `FINDING_FALSE_POSITIVE_CLASSIFIED`: approver and rationale.
- `FINDING_DUPLICATE_LINKED`: primary finding ID.
- `FINDING_SEVERITY_CHANGED`: old/new levels, approver, reason.
- `FINDING_OWNER_CHANGED`: old/new owners and accountability.
- `FINDING_SLA_BREACHED`: SLA type and timestamp.
- `REMEDIATION_PLAN_APPROVED`: plan, version, risk owner.
- `REMEDIATION_ACTION_APPLIED`: change/job and target evidence.
- `TARGET_STATE_OBSERVED`: readback state, source/version.
- `EFFECTIVE_ACCESS_VERIFIED`: outcome and tested scope.
- `VERIFICATION_FAILED`: unmet criteria.
- `RISK_EXCEPTION_APPROVED`: risk acceptance, scope, expiry.
- `RISK_EXCEPTION_EXPIRED`: never automatically treats finding as clean.
- `FINDING_VERIFIED_CLOSED`: verifier, criteria version, evidence.
- `FINDING_REOPENED`: recurrence, root cause, prior closure.
- `FINDING_EVIDENCE_ACCESS`: when sensitive evidence is read/exported.
- `FINDING_POLICY_OVERRIDDEN`: exception/rule override actions.

### 18.2. Never Overwrite Decision History

Example:

```text
10:00 FINDING_REGISTERED severity=HIGH
10:10 OWNER_ASSIGNED cloud-iam-team
10:15 REMEDIATION_STARTED
10:20 TARGET_ROLE_ABSENT_OBSERVED
10:25 VERIFICATION_FAILED because token still usable
10:40 TOKEN_REVOKED_VERIFIED
10:45 FINDING_VERIFIED_CLOSED
11:30 FINDING_REOPENED because stale connector re-granted role
```

Dashboards can show current status `REOPENED`, yet **event history must never delete records of prior closure**. This proves recurrence detection speed and remediation efficacy.

### 18.3. Illustrative Event Schema

```json
{
  "eventId": "faudit-event-000391",
  "eventType": "FINDING_STATUS_CHANGED",
  "findingId": "IAM-AUD-2026-0187",
  "findingRevisionBefore": 7,
  "findingRevisionAfter": 8,
  "fromStatus": "PENDING_VERIFICATION",
  "toStatus": "VERIFIED_CLOSED",
  "actorRef": "auditor-verifier-07",
  "actorRole": "INDEPENDENT_VERIFIER",
  "decisionReason": "Acceptance criteria met on scoped paths",
  "criteriaVersion": "leaver-privileged-v3",
  "evidenceRefs": [
    "evidence/cloud/role-readback-811",
    "evidence/pam/session-revoke-922"
  ],
  "unknownPaths": [],
  "occurredAt": "2026-12-01T10:45:00+07:00",
  "correlationId": "jml-leaver-person-1045-v75"
}
```

This is synthetic data. Never insert raw access tokens, private keys, unneeded HRIS PII, or API Authorization headers into audit events.

## 19. Integrity and Traceability of Evidence

### 19.1. Three Audit Questions

1. **Completeness:** does evidence exist for mandatory actions and in-scope systems?
2. **Integrity:** was evidence altered/deleted without proper authority?
3. **Attribution:** who/which system made the change and who verified it?

Hashed/signed logs aid integrity yet cannot fix completeness if an agent **never logged the event initially**.

### 19.2. Protective Layers

| Layer | Usable Controls |
|---|---|
| Source | Structured logging, clock checks, correlation IDs. |
| Transport | TLS, authentication, backpressure, retries, buffering. |
| Ingestion | Schema validation, dedup, sequence gap detection. |
| Storage | Append-only/WORM where applicable, versioning, retention. |
| Access | RBAC/ABAC, least privilege, separation of duties. |
| Evidence integrity | Hashes/checksums/signatures per risk requirements. |
| Recovery | Backups/replication, restore testing. |
| Monitoring | Alerts when logging stops, ingest lags, or tampering occurs. |
| Privacy | Data minimization, encryption, restricted exports. |

### 19.3. Evidence Can Span Multiple Systems

A residual access finding may hold:

- HRIS event `TERMINATED`.
- IAM desired state `ABSENT`.
- Provisioning log `REVOKE_DISPATCHED`.
- SCIM response `204`.
- SaaS role query `PRESENT`.
- PAM session log `ACTIVE`.
- SIEM anomalous authentication alert.
- Post-remediation target query `ABSENT`.
- Controlled access denial proof if authorized.

Retain **stable references, identity/target IDs, policy versions, and timestamps** to reconstruct from sources rather than attaching context-free screenshots.

### 19.4. Evidence Repository Differs from Ticket Attachments

Ticketing systems serve as user interfaces, yet attachments are easily altered, expire, or receive overly broad read permissions. For sensitive findings, store evidence in a **repository with dedicated access controls** and immutable references from tickets.

Evidence reads should be logged when warranted; never allow remediation implementers to delete proof of their own actions.

## 20. Privacy and Data Security in Audit Findings

### 20.1. Data Minimization

Audit findings often touch sensitive HR records. Never record:

- Passwords, API keys, private keys, session cookies.
- Raw OAuth access/refresh tokens.
- Recovery codes, OTPs, recovery secrets.
- Full HRIS personal dossiers when only employment state is needed.
- Bank account numbers, unrelated national ID documents.
- Payroll contents or medical records when unnecessary.
- Unredacted SCIM requests/responses holding sensitive fields.
- Business transaction payloads unneeded for SoD proof.

Substitute **opaque stable IDs**, access-controlled evidence references, minimal attributes, and scoped conclusions.

### 20.2. Findings Can Still Constitute Personal Data

Even `personId`, `department`, and `targetAccess` can link to a specific individual. Define:

- Who can view findings by department/tenant.
- Who can export identity-bearing reports.
- Retention, deletion, and legal hold.
- Permitted data usage purposes.
- Encryption in transit/at rest.
- Securing search indexes and exported CSVs.
- Redaction prior to executive reporting.

### 20.3. Do Not Leak Secrets in Error Reasons

For example, a connector returns:

```text
401 Unauthorized: bearer=eyJ... (RAW TOKEN)
```

Never place the raw message into findings. Parse/redact at source or adapter, log error type `CONNECTOR_AUTHENTICATION_FAILED`, and store a protected reference if investigation genuinely requires it.

A leak into SIEM/tickets may require handling as a **credential compromise**, not just deleting dashboard text.

### 20.4. Log Injection and Notifications

Finding titles, usernames, or exception reasons can hold special characters, HTML, or command-like strings. When rendering/notifying:

- Escape per UI context.
- Use structured serialization.
- Never execute Markdown/HTML/scripts from untrusted fields.
- Validate lengths and encodings.
- Prevent attackers from crafting titles that spoof alerts.

## 21. Deduplication, Grouping, and Recurrence

### 21.1. Why Do Findings Often Duplicate?

One direct admin role can be flagged by:

- Daily reconciliation.
- Access Review campaigns.
- PAM privileged entitlement audits.
- SIEM rules.
- External auditors.
- Compliance scanners.

If every scan creates unlinked tickets, operations wastes effort and KPIs distort finding counts.

### 21.2. Suggested Dedup Key

```text
dedupKey =
  normalizedControlId
  + canonicalIdentityRef
  + targetSystemAndTenant
  + entitlementOrCapabilityAndScope
  + activeViolationWindow
```

This is a conceptual formula needing source/version and policy refinements. **Never merge findings across distinct tenants solely due to matching user/role names.**

### 21.3. Distinguishing Duplicates and Recurrence

| Case | Example | Handling |
|---|---|---|
| Duplicate | Two scanners spot the same role at the same time. | Link to one primary finding, keep both evidence sources. |
| Distinct scope | Same human across two distinct tenants. | Potentially two findings, linked by cause. |
| Related root cause | Multiple Leavers miss local accounts. | Individual findings + problem/root-cause item. |
| Recurrence | Role removed then re-granted post-closure. | Reopen or create new linked finding per policy. |
| False positive | Wrong mapping rule, target lacks actual access. | Mark false positive with evidence, fix detector. |
| Unknown | Cannot read effective status. | Keep investigation/coverage gap, never merge into PASS. |

### 21.4. Idempotent Ingestion

If a broker replays an event with the same `sourceEventId`:

- Do not unconditionally spawn a new finding.
- Optionally record duplicate-received metrics.
- Never wipe detection evidence from other sources.
- Never reset `firstObservedAt`.
- Never reset SLAs on repeat events.
- Never close a REOPENED finding using an old result.

### 21.5. When Findings Should Group by Root Cause

If 500 Leavers retain access in one app due to connector mapping, maintain:

- One **problem/control deficiency finding** for the connector.
- Specific **exposure findings** for high-risk identities/roles.
- One shared remediation program.
- Coverage and remaining effective access metrics.

Never rely solely on one "fix connector" ticket, because **high-risk individual exposures** may need immediate containment.

## 22. Root Cause Analysis (RCA), CAPA, and Recurrence Prevention

### 22.1. Distinguishing Defect, Symptom, and Root Cause

Example:

```text
Symptom:
  Leaver person-1045 retains role supplier-maintainer.

Technical defect:
  SCIM connector removes groups only, skipping direct app roles.

Process defect:
  Inventory fails to list this direct entitlement.

Root cause:
  Application onboarding lacks access-model review
  and lacks target reconciliation for direct grants.
```

Removing just one user's role is **containment**, not root-cause remediation.

### 22.2. CAPA in IAM

**Corrective Action:** fix existing discrepancies.

**Preventive Action:** update policies, connectors, inventories, tests, or governance to prevent repeats.

| Category | Example |
|---|---|
| Containment | Disable account/terminate sessions upon confirmed risk. |
| Corrective | Revoke direct app role, rotate exposed keys. |
| Root-cause fix | Fix mapping and sync lifecycles. |
| Preventive | Test Mover/Leaver end-to-end when onboarding SaaS. |
| Detective | Periodic reconciliation and privileged-residue alerts. |
| Governance | Assign target owners, access reviews, SoD approvals. |
| Verification | Retest with synthetic Leaver and target readbacks. |

### 22.3. RCA May Not Be Known Immediately

Never delay blocking risky access while hunting for root cause. Track separately:

```text
containmentStatus = VERIFIED
rootCauseStatus   = INVESTIGATING
preventiveAction  = OPEN
findingStatus     = IN_REMEDIATION
```

Depending on policy, separate immediate access findings from long-term control-deficiency findings while linking them clearly so accountability isn't lost.

### 22.4. Avoid Vague Root Causes

"Human error" or "connector issue" is too broad without specifying:

- Which config/logic failed?
- Why did tests miss it?
- Why didn't inventory/owners see it?
- Why did exceptions or retries allow residual access?
- What change makes the bug impossible to repeat or caught early?
- Who verifies the fix?

A useful RCA leads to **actions with verifiable criteria**, not just prose descriptions.

## 23. Integration Architecture for Audit Finding Tracking

### 23.1. Involved Systems

- **HRIS:** source of employment states and lifecycle effectiveAt.
- **IAM/IGA:** desired entitlements, identity mappings, workflows.
- **IdP/SSO:** login/session/federation states.
- **SCIM/connector:** account/group provisioning.
- **PAM/PIM:** privileged eligibility, activations, sessions.
- **Target systems:** actual roles, local accounts, API keys.
- **Reconciliation engine:** desired vs. observed/effective.
- **SIEM/security analytics:** alerts/detections.
- **Audit finding service:** canonical findings, state machine, owners, SLAs.
- **Ticket/change manager:** remediation tasks, approvals.
- **Evidence repository:** protected observations and reports.
- **Reporting/KPI:** tracking risk exposure and closure quality.

### 23.2. Architecture Diagram

```mermaid
flowchart TD
    HR["HRIS / JML"] --> IAM["IAM / IGA"]
    IAM --> CON["SCIM / Provisioning"]
    CON --> TAR["SaaS / Cloud / Directory"]
    IDP["IdP / SSO"] --> RECON["Reconciliation"]
    IAM --> RECON
    TAR --> RECON
    PAM["PAM / PIM"] --> RECON
    SIEM["SIEM / Security signals"] --> FIND["Audit finding tracker"]
    RECON --> FIND
    REVIEW["Access Review / SoD"] --> FIND
    FIND --> TICKET["Remediation ticket / Change"]
    TICKET --> CON
    TICKET --> TAR
    TAR --> EVID["Target evidence / Readback"]
    EVID --> FIND
    FIND --> AUD["Append-only audit / Evidence store"]
    FIND --> KPI["Risk / SLA / Coverage reporting"]
```

The diagram shows logical roles, not implying every source supports real-time readback or revocation. **Coverage metadata** is mandatory to identify where verification remains impossible.

### 23.3. State Transitions and Audits Should Be Atomic Where Appropriate

A common bug:

```text
Finding database: status = VERIFIED_CLOSED
Process crashes before writing audit event.
Auditor sees no approval or evidence of closure.
```

Use a **transactional outbox** in the same transaction saving finding state + event to prevent losing events on publish. Publishers/consumers must still handle retries/idempotency rather than claiming system-wide exactly-once delivery.

### 23.4. Event-Driven and Scheduled Checks

- Reconcile immediately after Mover/Leaver.
- Scan periodically for drift/out-of-band grants.
- Trigger verification when remediation jobs report applied.
- Reopen when target states revert to violation.
- Remind owners ahead of due dates/exception expiries.
- Escalate when high-risk findings stay OPEN past deadline.
- Record UNKNOWN on source/API outages.
- Monitor data freshness and collector health.

### 23.5. Automation Cannot Self-Close Every Risk

Automation can:

- Create findings.
- Assign owners from resource catalogs.
- Set SLAs per risk policy.
- Pull evidence.
- Compare target states.
- Propose closure when criteria are met.

Yet connector workers must never autonomously:

- Downgrade severity outside policy.
- Self-approve risk exceptions.
- Delete evidence.
- Self-declare independent verification for their own actions.
- Skip unknown paths to force CLOSED.

## 24. SQL: Finding Overdue Findings and Residual Access

Assumes a learning schema:

```text
iam_findings(
    finding_id,
    finding_type,
    subject_id,
    target_system_id,
    target_tenant_id,
    status,
    severity,
    accountable_owner,
    first_observed_at,
    detected_at,
    due_at,
    last_updated_at,
    revision
)

finding_evidence(
    evidence_id,
    finding_id,
    evidence_type,
    observed_state,
    coverage,
    observed_at,
    verified_by
)

finding_status_events(
    event_id,
    finding_id,
    from_status,
    to_status,
    actor_id,
    occurred_at
)
```

This is a minimal schema. Production needs separate entitlement/resource scopes, lifecycle effectiveAt, exceptions, risk scores, operation references, desired state/versions, and evidence access controls.

### 24.1. Unclosed Overdue Findings

```sql
SELECT finding_id,
       finding_type,
       severity,
       accountable_owner,
       due_at,
       status
FROM iam_findings
WHERE due_at < CURRENT_TIMESTAMP
  AND status NOT IN (
      'VERIFIED_CLOSED',
      'FALSE_POSITIVE',
      'DUPLICATE'
  )
ORDER BY severity DESC, due_at ASC;
```

This is an example. `ORDER BY severity DESC` works only if severity strings sort alphabetically by priority; production should sort by severity rank/priority numbers. `EXCEPTION_ACTIVE` exceptions still require deadline management, never silently omitted from reports.

### 24.2. Finding Leaver Findings Missing Effective-Access Evidence

```sql
SELECT f.finding_id,
       f.subject_id,
       f.target_system_id,
       f.status
FROM iam_findings f
WHERE f.finding_type = 'LEAVER_PRIVILEGED_ACCESS_RESIDUAL'
  AND NOT EXISTS (
      SELECT 1
      FROM finding_evidence e
      WHERE e.finding_id = f.finding_id
        AND e.evidence_type = 'EFFECTIVE_ACCESS'
        AND e.observed_state = 'DENY'
        AND e.coverage = 'VERIFIED'
  );
```

This query finds **missing DENY-type evidence** in this schema; it does not prove access remains active, nor verify evidence **freshness/scope**. Never use simple queries to auto-transition findings to VERIFIED_CLOSED.

### 24.3. Reading Latest Observations

```sql
WITH ranked AS (
  SELECT e.*,
         ROW_NUMBER() OVER (
           PARTITION BY e.finding_id, e.evidence_type
           ORDER BY e.observed_at DESC, e.evidence_id DESC
         ) AS rn
  FROM finding_evidence e
)
SELECT f.finding_id,
       f.status,
       r.evidence_type,
       r.observed_state,
       r.coverage,
       r.observed_at
FROM iam_findings f
LEFT JOIN ranked r
  ON r.finding_id = f.finding_id
 AND r.rn = 1
WHERE f.status IN (
    'PENDING_VERIFICATION',
    'IN_REMEDIATION',
    'REOPENED'
);
```

Note that if a finding covers multiple targets/scopes, partition by **target identity + entitlement + verification path**, not just `finding_id/evidence_type`. Latest observation may not be authoritative if collector clocks/sources differ; production must check reliability/freshness.

### 24.4. Detecting Closed Findings Lacking Closure Events

```sql
SELECT f.finding_id, f.accountable_owner, f.last_updated_at
FROM iam_findings f
WHERE f.status = 'VERIFIED_CLOSED'
  AND NOT EXISTS (
    SELECT 1
    FROM finding_status_events e
    WHERE e.finding_id = f.finding_id
      AND e.to_status = 'VERIFIED_CLOSED'
  );
```

This is a simple **audit integrity check**, not replacing signatures/append-only/sequence checks. An existing closure event is also insufficient alone; verify actor, evidence, version, and authorization.

## 25. Java: Finding State Transitions and Closure Gate Checks

Examples below illustrate logic using `Clock` for testable time without external SDK dependencies. Production must add RBAC/SoD, transactions/outboxes, persisted versioning, schema validation, target APIs, secret protection, and integration tests.

### 25.1. Status Definitions

```java
enum FindingStatus {
    DETECTED,
    TRIAGING,
    NEEDS_EVIDENCE,
    VALIDATED,
    ASSIGNED,
    IN_REMEDIATION,
    PENDING_VERIFICATION,
    EXCEPTION_ACTIVE,
    VERIFIED_CLOSED,
    FALSE_POSITIVE,
    DUPLICATE,
    REOPENED
}

enum VerificationOutcome {
    VERIFIED_PASS,
    VERIFIED_FAIL,
    UNKNOWN_COVERAGE
}
```

### 25.2. Finding Snapshot

```java
import java.time.Instant;
import java.util.Set;

record AuditFinding(
    String findingId,
    String subjectId,
    String targetSystemId,
    String targetTenantId,
    FindingStatus status,
    String accountableOwner,
    String remediationTeam,
    Instant detectedAt,
    Instant dueAt,
    long revision,
    Set<String> requiredVerificationPaths
) {}
```

`requiredVerificationPaths` should store stable identifiers for **role/account/session/token/tenant scopes** requiring checks. Never store secrets or unnecessary PII.

### 25.3. Verification Outcomes per Access Path

```java
import java.time.Instant;

record VerificationEvidence(
    String findingId,
    String verificationPath,
    VerificationOutcome outcome,
    Instant observedAt,
    String verifierId,
    String evidenceRef
) {}
```

### 25.4. Simple Closure Gate

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

final class FindingClosureGate {
    private final Clock clock;
    private final Duration maxEvidenceAge;

    FindingClosureGate(Clock clock, Duration maxEvidenceAge) {
        if (maxEvidenceAge.isNegative() || maxEvidenceAge.isZero()) {
            throw new IllegalArgumentException("Invalid evidence age");
        }
        this.clock = clock;
        this.maxEvidenceAge = maxEvidenceAge;
    }

    boolean canClose(
            AuditFinding finding,
            List<VerificationEvidence> evidence
    ) {
        if (finding.status() != FindingStatus.PENDING_VERIFICATION) {
            return false;
        }

        Instant now = clock.instant();
        Map<String, VerificationEvidence> latest = evidence.stream()
            .filter(e -> finding.findingId().equals(e.findingId()))
            .collect(Collectors.toMap(
                VerificationEvidence::verificationPath,
                e -> e,
                (a, b) -> a.observedAt().isAfter(b.observedAt()) ? a : b
            ));

        for (String path : finding.requiredVerificationPaths()) {
            VerificationEvidence observed = latest.get(path);
            if (observed == null
                    || observed.outcome() != VerificationOutcome.VERIFIED_PASS
                    || observed.observedAt().isBefore(now.minus(maxEvidenceAge))
                    || observed.observedAt().isAfter(now)) {
                return false;
            }
        }
        return !finding.requiredVerificationPaths().isEmpty();
    }
}
```

**Important limitation:** This example **does not yet ensure** evidence is truly authoritative, verifiers are independent, source versions are current, zero pending stale jobs exist, or no regrant events happened between readback and closure. Production must verify those conditions within the **same concurrency-protected closure decision**, rather than relying solely on available evidence lists.

`Collectors.toMap` picks one when two evidences share identical timestamps per its merge rule; real apps need unique event IDs/sequences/source priorities for deterministic tie-breaking.

### 25.5. Atomic State Transition Pseudocode

```text
closeFinding(findingId, expectedRevision, verifier):
    finding = readAuthoritativeFinding(findingId)

    require verifier.hasPermission("finding.verify")
    require independencePolicySatisfied(verifier, finding)
    require finding.status == PENDING_VERIFICATION

    evidence = collectFreshAuthoritativeTargetEvidence(finding)
    result = evaluateAcceptanceCriteria(
        finding.criteriaVersion, finding.scope, evidence
    )

    if result.UNKNOWN:
        appendAudit(VERIFICATION_INCONCLUSIVE)
        keepFindingOpen()
        return

    if result.FAIL:
        appendAudit(VERIFICATION_FAILED)
        moveToRemediation()
        return

    atomic transaction:
        current = readForUpdate(findingId)
        require current.revision == expectedRevision
        require current.status == PENDING_VERIFICATION
        require current.lifecycleDesiredVersion == verifiedVersion
        require noDisqualifyingEventsSinceEvidence(current)

        update status=VERIFIED_CLOSED
        update verifiedAt=trustedClock.now()
        update verifiedBy=verifier.stableId
        increment revision
        appendOutbox(FINDING_VERIFIED_CLOSED, evidenceRefs)

    return COMPLETED
```

This is conceptual pseudocode. Across distributed systems, checking `noDisqualifyingEventsSinceEvidence` cannot be atomic with every external target; use version/freshness windows, readbacks, and post-closure surveillance based on risk.

### 25.6. Testing with a Fixed Clock

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

class ClosureGateExample {
    static FindingClosureGate createForTest() {
        Clock fixed = Clock.fixed(
            Instant.parse("2026-12-01T03:00:00Z"),
            ZoneOffset.UTC
        );
        return new FindingClosureGate(fixed, Duration.ofMinutes(10));
    }
}
```

Complete unit tests should cover evidence right before/after freshness boundaries, UNKNOWN, missing paths, unauthorized verifiers, stale desired versions, and close/reopen races. `Clock.fixed` tests **time** cleanly yet does not replace integration tests against real targets.

## 26. KPIs, Dashboards, and Finding Resolution Quality

### 26.1. Core KPIs

| KPI | What It Measures? | Interpretation Warning |
|---|---|---|
| **Open findings by risk** | Open findings count by severity/scope. | Do not look only at raw totals. |
| **Age of open findings** | Time from firstObserved/detected to now. | Aged findings carry high risk even with few events. |
| **SLA compliance** | Share meeting defined targets. | Never reset deadlines via reopen/reassign. |
| **Mean/median time to triage** | Time to classify findings. | Measure detection lag separately. |
| **Time to containment** | From detection to blocking risky path. | Containment does not equal systemic root-cause fix. |
| **Time to verified remediation** | Until verification PASSes. | Never use ticket Done or API ACK. |
| **Leaver residual access duration** | From effective termination to effective DENY. | Requires trustworthy source timestamps. |
| **Privileged finding exposure** | Active/unknown privileged permissions. | Prioritize high-risk pathways. |
| **Evidence freshness/coverage** | Share of paths with fresh readbacks. | Never count UNKNOWN as PASS. |
| **Reopen/recurrence rate** | Closed findings reappearing. | Measures root-cause correction efficacy. |
| **Exception expiry compliance** | Expired exceptions handled properly. | Never blend exceptions with remediated. |
| **False-positive rate** | Rule signals not reflecting violations. | Do not cut false positives by hiding alerts. |
| **Orphan finding rate** | Findings lacking valid owners. | Owner JML impacts operations. |
| **Control coverage** | How many identities/targets/roles inspected. | Never report zero findings when un-scanned. |
| **Retest pass rate** | Remediations passing re-check. | Separate staging from production evidence. |

### 26.2. Easily Gamed KPIs

- High closed finding counts can stem from **wrongful closure/duplicate suppression**.
- High SLA compliance can stem from **uncontrolled deadline extensions**.
- Zero high-risk findings can stem from **disconnected scanners**.
- Short resolution times can stem from **counting only API ACKs**.
- Few false positives can stem from rules that **detect nothing**.
- Zero recurrence can stem from **never re-running reconciliation**.

Good dashboards publish **coverage, missing sources, exception counts, and evidence quality** alongside finding counts.

### 26.3. Segmenting Reports

- **Executive:** residual high-risk exposure, due dates, trends, and root-cause themes.
- **IAM operations:** queues, connector failures, owner tasks, retries.
- **Security:** privilege/session/token risks, containment, and incidents.
- **Audit:** control criteria, test evidence, exceptions, verifiers/closures.
- **Application owner:** specific targets/entitlements, remediation instructions.
- **Privacy/compliance:** evidence access/retention and policy adherence.

Never expose raw person/HRIS data broadly just to build dashboards.

## 27. Testing Audit Finding Tracking: Practical Matrix

### 27.1. Registration, Identity, and Triage

| ID | Test | Expected |
|---|---|---|
| `AF-01` | Valid signal from reconciliation. | Finding created with source/evidence/control. |
| `AF-02` | Two scanners report same role on same tenant. | Dedup/link sources without losing evidence. |
| `AF-03` | Same role yet different tenants. | Never mis-merge scopes. |
| `AF-04` | Email reused for new human. | Never auto-map to same identity. |
| `AF-05` | Secondary account missing personId. | UNKNOWN_MAPPING/triage, never dropped. |
| `AF-06` | Evidence too stale per policy. | NEEDS_EVIDENCE, never blindly VALIDATED. |
| `AF-07` | False rule alert due to changed role mapping. | FALSE_POSITIVE with review/evidence. |
| `AF-08` | Finding marked HIGH yet target insensitive. | Reassessment with reason and audit trail. |
| `AF-09` | Signal missing target tenant. | Never modify/decide permissions blindly. |
| `AF-10` | Duplicate event from broker replay. | Idempotent ingest, preserve firstObservedAt. |

### 27.2. Ownership, SLA, and Risk Exceptions

| ID | Test | Expected |
|---|---|---|
| `AF-11` | Finding lacks accountable owner. | Orphan queue + escalation. |
| `AF-12` | Owner Leaver/Mover to another team. | Audited reassignment without unlawful SLA reset. |
| `AF-13` | Finding passes dueAt. | SLA breach event + alert. |
| `AF-14` | Operator edits deadline backward/forward. | Authorization/approval rules, preserve old/new. |
| `AF-15` | Unapproved risk exception. | Never EXCEPTION_ACTIVE. |
| `AF-16` | Exception approved with exact TTL/scope. | Separate accepted risk from remediated. |
| `AF-17` | Exception expires. | Return to remediation/reevaluation and alert. |
| `AF-18` | Exception scoped to tenant A, finding in tenant B. | Never applies outside scope. |
| `AF-19` | Implementer self-marks verified when policy mandates independence. | Reject SoD/self-verification. |
| `AF-20` | Compensating control claimed without evidence. | Risk reduction not treated as verified. |

### 27.3. Remediation, Evidence, and Closure

| ID | Test | Expected |
|---|---|---|
| `AF-21` | Connector returns 204 post-revoke. | PENDING_VERIFICATION, no auto-close. |
| `AF-22` | Target retains direct grant. | Verification FAILs / remediation stays open. |
| `AF-23` | SCIM group removed yet SaaS token still usable. | Effective-access residual/UNKNOWN per evidence. |
| `AF-24` | PAM UI session closed yet target SSH active. | Not VERIFIED_CLOSED. |
| `AF-25` | Target readback stale outside freshness window. | NEEDS_EVIDENCE. |
| `AF-26` | One required verification path UNKNOWN. | Closure gate DENYs. |
| `AF-27` | Sufficient rightly scoped evidence and current version. | Eligible for independent closure. |
| `AF-28` | Target role reappears post-closure. | REOPENED/linked recurrence. |
| `AF-29` | Stale Mover job grants access post-Leaver. | Reopen, fix job/event versioning. |
| `AF-30` | Two verifiers transition state concurrently. | Optimistic concurrency, one valid transition. |
| `AF-31` | Historical evidence edited on CLOSED finding. | Append correction, no silent overwrite. |
| `AF-32` | Root cause open while access already revoked. | Separate containment and preventive tasks per governance. |
| `AF-33` | Target forbids effective-access tests. | Record limitation/UNKNOWN, avoid overclaiming. |
| `AF-34` | Rehire post-Leaver shares same email. | Never auto-restore old rights, clear finding linkage. |
| `AF-35` | SCIM operation times out with unknown outcome. | Readback/triage before concluding failure. |

### 27.4. Security, Logging, and Integration

| ID | Test | Expected |
|---|---|---|
| `AF-36` | Audit event contains access token. | Redaction/leakage detection and incident handling. |
| `AF-37` | Admin attempts deleting finding history. | Tamper control/alert per policy. |
| `AF-38` | Tracker DB commits, event publish fails. | Outbox/backfill prevents log loss. |
| `AF-39` | Report exports HR data beyond audience. | RBAC/privacy access DENY. |
| `AF-40` | Connector outage causes scanner to report 0 findings. | Coverage UNKNOWN, never declare clean. |
| `AF-41` | SoD re-checked only on final desired state. | Catch toxic transition overlaps. |
| `AF-42` | Ownerless service principal. | Governance finding + handover. |
| `AF-43` | Credential rotated yet target accepts old key. | Verification FAILs. |
| `AF-44` | Back-channel logout event hasn't reached app. | Session-coverage gap explicitly recorded. |
| `AF-45` | Evidence ref points to inaccessible store. | Broken evidence link/retention finding. |
| `AF-46` | Policy rule version changes post-detection. | Preserve historical rule, audited re-evaluation. |
| `AF-47` | User granted access outside approval workflow. | Direct-grant finding, linked evidence. |
| `AF-48` | Reviewer requests REMOVE yet target unrevoked. | Finding stays OPEN/PENDING. |
| `AF-49` | Finding "closed" yet lacks closure audit event. | Audit integrity alert. |
| `AF-50` | Dashboard reports zero high-risk while collector fails. | Disclose coverage gap, do not report PASS. |

### 27.5. PASS Criteria for Finding Tracking Systems

- State transitions adhere to roles/policies.
- Event history is never lost or silently edited.
- Identity/tenant/entitlement mappings are accurate.
- Due dates, SLAs, and exceptions never auto-reset.
- Severity is grounded and audited.
- Risk findings have owners and escalations.
- Remediation connects tickets to targets.
- Closure has rightly scoped, fresh, independent evidence when required.
- UNKNOWN/partial/failed verifications are never flipped to clean.
- Stale JML Leaver/Mover events do not reopen access.
- Service identities hold dedicated owners.
- Reports explicitly state coverage limits.

## 28. Case Study 1: Leaver Retains Cloud Administrator Access

### 28.1. Context

An enterprise uses HRIS, IdP/SSO, IGA/SCIM, a cloud tenant, PAM, and SIEM. Employee **Mai** departs effective 09:00. A secondary cloud admin account belonging to Mai is unmanaged by SCIM groups and retains direct privileges.

### 28.2. Timeline

```text
09:00 HRIS Leaver effective version=75
09:01 IAM subject TERMINATED
09:02 IdP disabled observed
09:04 SCIM PATCH active=false ACK
09:05 Reconciliation finds direct cloud Global Admin PRESENT
09:06 Finding IAM-AUD-0187 created HIGH
09:07 Owner assigned cloud-security
09:08 Security containment blocks privileged authentication
09:10 Target role revoke requested
09:12 Target role ABSENT readback
09:15 Session/token paths evaluated; one UNKNOWN
09:18 Additional token revocation method applied
09:20 Independent evidence verifies required scoped paths DENY
09:25 Finding VERIFIED_CLOSED with evidence links
```

Timestamps are illustrative, not a standard SLA.

### 28.3. Why Not Close at 09:04?

`SCIM 204` is only an ACK for one account operation at the SCIM target; direct cloud privileges sit out of scope. A Leaver finding **cannot close based on one system disabling the user**.

### 28.4. Evidence Block

| Evidence | Source | Reliability/Limits |
|---|---|---|
| Employment terminated | HRIS event version 75. | Authoritative for human lifecycle. |
| IdP login disabled | IdP readback. | Does not prove direct cloud roles/sessions. |
| Direct Global Admin present | Cloud IAM role query. | Assignment observed, session uncertain. |
| Cloud role absent | Cloud IAM role readback. | Assignment removed. |
| Privileged auth blocked | Target authorization log. | Proves checked path. |
| Token/session remediation | PAM/issuer logs. | Per provider semantics and coverage. |
| Closure | Independent audit finding event. | Proves decision and evidence scope. |

### 28.5. Root Causes and Recurrence Prevention

- Direct cloud roles omitted from inventory.
- Secondary account unlinked to stable human ID.
- SCIM disables app account only.
- No cloud-role reconciliation on Leavers.
- No alert when privileged accounts survive HRIS termination.

Actions:

1. Add cloud account mappings into IAM/IGA.
2. Govern direct grants or remove them from default policies.
3. Run privileged reconciliation immediately on Leavers.
4. Check token/session revocation support and limits.
5. Write tests for stale events, direct roles, and secondary accounts.
6. Deploy a residual privileged findings dashboard.

### 28.6. Case Conclusion

**Closure is justified** once privileged scope is verified absent and remaining UNKNOWN paths are governed per requirements, not when the first ticket hits Done. If access reappears post-closure from a job retry, reopen/link recurrence and fix the root cause.

## 29. Case Study 2: Mover Creates an SoD Conflict

### 29.1. Context

Employee **Huy** moves Procurement → Finance. Simultaneously active:

- `vendor.bank-account.modify`.
- `payment.release`.

Policy forbids one human from holding both capabilities within the same legal entity without a valid exception.

### 29.2. Detection

```text
10:00 HRIS Mover effective
10:01 IAM grants payment.release role
10:02 Procurement revoke command dispatched
10:03 Connector timeout; outcome UNKNOWN
10:04 Reconciliation: vendor.bank-account.modify still PRESENT
10:05 SoD rule detects static conflict
10:06 Finding opens with scope VN01 and rule v4
10:07 Payment release blocked pending remediation
10:12 Procurement direct role removed
10:13 Role and transaction authorization verified
10:20 SoD finding VERIFIED_CLOSED on tested scope
```

### 29.3. What Must Be Recorded

- Underlying human ID, not just admin accounts.
- Business capability mapping and source role IDs.
- Legal entity/project scope.
- SoD rule version.
- Transition ordering.
- Presence or absence of actual violating transactions.
- Interim controls while the conflict persisted.
- Target readbacks for both capabilities.
- Independent evidence review.

### 29.4. Static Conflict Differs from Confirmed Transaction Abuse

If roles co-exist without unauthorized transactions, the finding is a **static/potential SoD conflict**, not automatically fraud. If audits prove the person both edited bank accounts and released payments, that is a **confirmed transaction violation** potentially requiring separate incident/fraud investigation.

### 29.5. Preventing Recurrence

Adjust workflows:

- Evaluate SoD across **actual transitional states**.
- Revoke old permissions before granting conflicting ones when policy demands.
- Never treat timeouts as guaranteed failures; read back.
- Block stale Mover jobs after Leaver.
- Require independent transaction approvals or time-boxed exceptions when business requires overlap.
- Run reconciliation post-role-change.

## 30. Case Study 3: Ownerless Workload Service Principal

### 30.1. Context

Service principal `release-deployer` holds production deployment rights. Its creator became a Leaver. Scans reveal:

- Listed owner is a departed account.
- Credentials unrotated per policy.
- Production deploy role remains necessary.
- Unclear who can read the secret.

### 30.2. Triage Without Blind Deletion

Disabling the principal immediately can halt production pipelines. Leaving it untouched risks machine identity abuse.

Approach:

1. Identify workload/business purpose and actual owning team.
2. Confirm recent principal usage via audits.
3. Establish a new accountable owner and approve scope.
4. Revoke personal access of the departed engineer.
5. Assess secret exposure, rotating/reissuing if needed.
6. Verify old credentials are no longer usable.
7. Narrow excess IAM permissions.
8. Update service catalog and JML owner-handoff flows.
9. Reconcile deployment roles and production targets.
10. Independent verifier closes finding when criteria pass.

### 30.3. Splitting Findings

Separate two distinct items:

- **Unowned service principal:** governance gap.
- **Credential potentially exposed:** security risk.

They are related yet have **different closure criteria**. A role gaining a new owner does not prove old keys were rotated.

## 31. Step-by-Step Operational Playbook for Audit Findings

### Step 1 — Ingest Finding

Store source, control/rule, observedAt, stable entity/target/tenant, and evidence refs. Flag unverified if data is missing.

### Step 2 — Check Immediate Containment Risks

Assess active privileged access, Leavers, exposed credentials, SoD transaction abuse, or tenant-wide privileges. Escalate to incident response when appropriate.

### Step 3 — Verify and Deduplicate

Check identity mappings, target scopes, actual permissions, events/versions, unexpired exceptions, and already-open findings.

### Step 4 — Assign Owner and Deadline

Use target/identity owner catalogs with backup escalations. Prevent orphaned findings if accountable people Mover/Leaver.

### Step 5 — Write Acceptance Criteria

Explicitly define desired account/role/session/credential states, verification methods, freshness windows, and evidence sources.

### Step 6 — Remediate Discrepancies

Implement containment, direct remediation, root-cause fixes, and preventive controls with proper change authority.

### Step 7 — Verify Independently

Never trust ticket Done alone. Read back target states, test effective access on authorized paths; mark UNKNOWN when APIs lack support.

### Step 8 — Close with Accurate Status Type

- `VERIFIED_CLOSED`: resolved with sufficient evidence.
- `FALSE_POSITIVE`: signal does not reflect a violation, backed by evidence.
- `DUPLICATE`: linked to primary finding.
- `EXCEPTION_ACTIVE`: risk conditionally accepted, never called remediated.
- `NEEDS_EVIDENCE`: insufficient data.
- `REOPENED`: recurrence detected.

### Step 9 — Monitor Recurrence

Run reconciliation/event-driven checks, check stale jobs, role drift, expired exceptions, and evaluate root-cause actions.

### Step 10 — Report with Coverage Limits

Report high-risk open counts, overdue counts, residual access, UNKNOWNs, exceptions, and verified counts; never rely on closed ticket counts as the sole metric.

## 32. Common Mistakes in Audit Finding Tracking

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Marking Closed on connector 200/204. | Target discrepancy persists. | Target readback/effective checks. |
| Treating IdP disabled as Leaver complete. | SaaS local accounts/tokens persist. | Cross-target verification. |
| Blending UNKNOWN with PASS. | Hides blind spots. | Explicit coverage statuses. |
| Calculating SLA from ticket time, skipping effectiveAt. | Fails to measure real exposure. | Maintain multiple clocks. |
| Resetting detectedAt on owner change. | Distorts KPIs. | Immutable first detection. |
| Treating risk exceptions as remediated. | Expired risks go untracked. | Time-boxed exception workflows. |
| Implementer self-verifying unchecked. | Lacks SoD independence. | Reviewer/compensating approvals. |
| Ignoring direct/inherited roles. | Group removed yet access persists. | Capability/effective access graphs. |
| Skipping session/token checks. | Access usable post-revocation. | Token/session-specific verification. |
| Checking SoD on final desired state only. | Toxic overlap mid-Mover. | Transition-aware SoD. |
| Deleting false-positive findings. | Loses rule-quality history. | Close as false-positive with evidence. |
| One generic ticket type for incidents and findings. | Fails high-risk triage. | Separate incident escalation. |
| Lacking backup owners. | Orphaned findings when owner Leavers. | Accountable teams/escalations. |
| Unversioned source events. | Old jobs re-grant access. | Current-state/version checks. |
| Omitting policy versions. | Cannot explain rule shifts. | Snapshot/reference rules. |
| Keeping screenshots lacking source/time. | Unreproducible evidence. | Metadata/provenance/retention. |
| Allowing admins to delete own audits. | Covers up violations. | Append-only + SoD/tamper alerts. |
| Writing raw tokens/PII into findings. | Secrets/personal data leaks. | Redaction + secure evidence refs. |
| Deduplicating by email only. | Merges wrong people/tenants. | Stable canonical IDs/scopes. |
| Grouping all Leavers into one ticket. | Unclear who retains access. | Per-exposure tracking + program root cause. |
| Fixing symptoms only. | Bugs recur. | CAPA/retests. |
| Not reopening when roles reappear. | False closures persist. | Recurrence monitoring. |
| Dashboard shows zero findings when collector fails. | False assurance. | Collector health/coverage KPIs. |
| Measuring time-to-close instead of time-to-effective-deny. | Ignores access exposure. | Target access evidence. |
| Ignoring policies of expired exceptions. | Non-compliant access turns permanent. | Expiry alerts + re-approvals. |

## 33. Scenario Exercises

### Scenario A — Revoke Command Just Sent

PAM connector returns `200 OK` for a role revoke request, yet cloud IAM API reports the user holds the role via a nested group.

**Question:** Can the finding be closed?

**Hint:** No. Readback/authorization shows another permission path persists. Analyze the effective access graph.

### Scenario B — Duplicate Findings

SIEM and reconciliation engine both alert on a Leaver's Global Admin role in tenant A.

**Question:** How to avoid two fragmented workflows?

**Hint:** Use canonical subject/target/tenant/entitlement scope dedup keys, linking both evidence sources.

### Scenario C — Insufficient Data

SaaS offers an account-disable API only, lacking a session-inspection API. IAM disabled the user and waits for access tokens to expire naturally.

**Question:** Which status should be used?

**Hint:** Account state may be VERIFIED while session/token paths are UNKNOWN or expiry-bounded per evidence; avoid overclaiming all access closed.

### Scenario D — Expired SoD Exception

Business owner approved a 14-day two-permission overlap, which expired yet the role remains active.

**Question:** When must reopening/escalation occur?

**Hint:** Monitor `exceptionExpiresAt`, re-evaluate role/transaction risk, and trigger remediation once valid approval ends.

### Scenario E — Owner Leaver

A high-risk finding sits open 10 days untouched because its accountable owner left the company.

**Question:** What governance mechanism is missing?

**Hint:** Team-tied ownership, backups/escalations, JML reassignment, and orphan-finding monitoring.

### Scenario F — Ticket Closed Yet Access Still ALLOWs

Remediation ticket reads Done. An API still accepts the Leaver's old token.

**Question:** Which evidence determines closure?

**Hint:** Scoped target authz/resource evidence, token/session handling, and independent verification—not ticket status.

### Scenario G — Root Cause Simply Says "Human Error"

Auditors find 30 Movers retaining old roles. Remediation ticket merely writes "remind IT staff to be careful".

**Question:** Why is this fix fragile?

**Hint:** Failed to uncover causes in connectors, event versioning, inventories, and missing reconciliation; requires testable CAPA.

### Scenario H — Rehire with Same Email

A former employee is rehired with the same email; the scanner links the old Leaver finding and clears the alert seeing the account ACTIVE.

**Question:** Is that safe?

**Hint:** No. Requires stable identity/employment versions and new approvals; historical roles do not auto-validate.

### Scenario I — Evidence Exposed

An auditor attaches a full HTTP request containing an SCIM bearer token to a ticket viewable by hundreds of staff.

**Question:** How must this be handled?

**Hint:** Credential compromise/data exposure procedure, rotate/revoke token, and source-side redaction—not merely deleting the surface attachment.

### Scenario J — Dashboard Says "All Fixed"

Zero high-risk findings reported this period. Inspection reveals the production cloud tenant collector lost read permissions for 2 weeks.

**Question:** What must the dashboard show?

**Hint:** Coverage UNKNOWN, ingestion/readback failure, potentially unobserved risk, and outage duration—never declaring the environment clean.

## 34. Checklist for IAM Audit Finding Tracking

1. Are audit findings, alerts, incidents, remediation tickets, and exceptions clearly defined?
2. Does every finding have a control criterion/rule version?
3. Are stable finding IDs and schema versions used?
4. Are source systems, detectors, event IDs, and observedAt present?
5. Are stable human/workload identities and account mapping provenance present?
6. Are target systems, tenants, resources, and entitlement/capability scopes present?
7. Are desired state, observed state, and effective access distinguished?
8. Are evidence confidence/freshness levels recorded accurately?
9. Does a state machine separate triage, remediation, verification, and closure?
10. Are UNKNOWN/NEEDS_EVIDENCE used instead of marking PASS when data is missing?
11. Does deduplication link without deleting evidence from other sources?
12. Is recurrence detected and reopened/linked to prior findings?
13. Do all important findings have owners/backups/escalations?
14. Is JML owner-handoff active when accountable people Mover/Leaver?
15. Is risk/severity driven by impact, reachability, privilege, and exposure?
16. Are severity change histories and approval authorities preserved?
17. Are multiple clocks tracked (detectedAt/effectiveAt/targetVerifiedAt/closedAt)?
18. Are SLAs/escalations risk-driven without unjustified clock resets?
19. Are containment plans ready for active privileged/Leaver access?
20. Are remediation owners, tasks, dependencies, and rollbacks ready when needed?
21. Are acceptance criteria set prior to remediation execution?
22. Is target readback executed post connector API ACK?
23. Are direct/nested/inherited/local roles outside IdP groups checked?
24. Are active tokens/sessions/PAM grants checked per risk scope?
25. Are SSO/IdP sessions evaluated separately from application sessions?
26. Are limits of SCIM `active=false` and group mappings understood?
27. Are static/dynamic/transaction SoD and rule scopes classified?
28. Are toxic overlaps checked mid-Mover transition?
29. Are stale events/jobs blocked from re-granting access post-Leaver?
30. Are rehires and contractor expiries tracked accurately?
31. Are service identity owners and credential lifecycles managed?
32. Is machine account decommissioning separated from human Leaver?
33. Is readback run post credential rotation, not trusting vault status alone?
34. Do risk exceptions have authority, scope, TTL, controls, and reviews?
35. Do expired exceptions automatically trigger re-evaluation/remediation?
36. Are independent verifiers/SoD enforced for high-risk closures?
37. Are evidence refs and provenance stored rather than ad-hoc screenshots?
38. Does the evidence store enforce proper access controls and retention?
39. Are structured append-only finding status events stored?
40. Are log completeness/tampering/ingestion gaps monitored?
41. Are transactional outboxes or designs preventing event loss post-DB-commit used?
42. Is source-side redaction active for tokens, secrets, and HRIS PII?
43. Are exports/dashboards protected against cross-tenant disclosure?
44. Are CAPA/root-cause tasks and post-fix retests tracked?
45. Are open findings reported by severity, age, and owner?
46. Is effective-deny latency measured rather than connector response time alone?
47. Are UNKNOWN coverage and collector health tracked?
48. Is concurrency/versioning tested when two actors update finding status?
49. Are false-positives, dedup, exception expiry, and reopens tested?
50. Are Leaver residual privileges and Mover toxic overlaps tested end-to-end?
51. Are verification limits clearly documented when targets lack APIs?
52. Can you prove **findings close only when actual access complies within tested scope, exceptions remain governed, and recurrences are never ignored**?

## Conclusion

**Audit finding tracking** is a continuous risk governance discipline of **Identity Audit**, not a scoreboard counting closed alerts. A strong finding connects **control criteria, source observations, identity/target scope, risk severity, owners, remediation, and verification evidence** across an audit-trailed state machine. **Triaging, containment, remediation, independent verification, risk exceptions, and recurrence** are distinct states/decisions; never use a single "Closed" checkbox to mask lingering access or coverage gaps.

In the **Identity Lifecycle**, **Joiner** requires checking timely provisioning and approvals, **Mover** requires catching old permissions/SoD conflicts, and **Leaver** requires verifying revocation of accounts, roles, tokens, and sessions at every target. **IdP/SSO/SCIM** are scoped authentication/provisioning components, **RBAC/ABAC** govern capabilities and policies, **PAM/PIM** controls privileges, and **service/workload identities** carry dedicated owners and credential lifecycles. **Audit logs, provisioning evidence, and reconciliation** supply the signals to detect and close findings based on observed outcomes.

Only when organizations measure **from when wrongful access appears until access is actually blocked**, protect evidence and decision accountability, honestly report **UNKNOWN_COVERAGE** paths, govern expired exceptions, and monitor recurring defects will audit finding programs **verifiably reduce residual access** without compromising operational safety.
