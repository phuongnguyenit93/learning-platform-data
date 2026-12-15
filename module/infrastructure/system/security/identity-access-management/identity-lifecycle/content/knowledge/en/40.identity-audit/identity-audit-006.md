# Approval Evidence in IAM Identity Lifecycle Audits

## 1. What Is Approval Evidence?

**Approval evidence** is a verifiable dataset proving that **an identity or access request/decision was reviewed and decided by an authorized person or mechanism according to policy at a specific point in time**.

In **Identity and Access Management (IAM)**, approval evidence must answer at minimum:

- **Who requested?** Manager, employee, service owner, or authorized workflow?
- **Who approved or rejected?** Stable identifier of the approver and their role.
- **What content was reviewed?** Identity, account, role/permission, resource, tenant, scope, duration, and justification.
- **Based on which policy?** Policy, role definition, risk tier, SoD, and validity conditions.
- **What was decided, and when?** APPROVE, REJECT, REQUEST_INFO, DELEGATE, WITHDRAW, or EXPIRE.
- **Is the decision still valid at execution time?** Did the Joiner–Mover–Leaver (JML) relationship, owner, policy, or permission change?
- **What happened in reality?** Did the target system grant/revoke access, or is it still pending or failed?
- **Can evidence be retrieved and trusted?** Audit trail, provenance, integrity, and access controls.

For example: a department head approves `finance_report_exporter` for Linh for three days for month-end closing. A single line `approved=true` is insufficient: auditors must know **whether the approver held authority over that report, which export rights were approved, whether SoD conflicts existed, what expiration date applied, and whether actual access was removed upon expiration**.

This lesson belongs to the **Identity audit** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, tied to the **Joiner–Mover–Leaver** model, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing **residual access**.

**Principle:** *Approved* does not mean *authorized under current policy*, does not mean *provisioned*, and does not mean *effective access verified*.

## 2. Distinguishing Approval, Authorization, Execution, and Attestation

| Concept | Question | Output | Limitations |
|---|---|---|---|
| **Request** | Who needs what and why? | Request with scope, reason, target | No access granted yet |
| **Approval decision** | Does the authorized person agree? | APPROVED/REJECTED with evidence | Policy may still block execution |
| **Authorization** | Under current policy, is the action permitted? | PERMIT/DENY from policy enforcement | Target state may not have changed yet |
| **Execution** | What did the connector/administrator try to do? | Task, API response, retries | HTTP success alone is insufficient |
| **Reconciliation** | Does actual state match desired state? | VERIFIED/PARTIAL/UNVERIFIED | Depends on observation coverage |
| **Attestation/recertification** | Is existing access still needed? | KEEP/REVOKE/MODIFY and evidence | REVOKE decision does not auto-remove rights |
| **Audit evidence** | Can we prove the decision chain and outcome? | Provenance and appropriate immutable records | Does not replace access controls |

A valid approval can **become invalidated prior to execution**: the employee becomes a Leaver, the approver loses authority, policy changes, the role is deprecated, or the request expires.

### 2.1. Approval Evidence Is Not Just a Screenshot

A screenshot of an "Approve" button does not fully prove who clicked it, whether full request details were displayed, which role version was approved, and whether the change executed. **Structured evidence** tied to authentication events and business change chains is required.

## 3. Why Is Approval Evidence Needed?

Typical failures without evidence governance:

1. A manager approves a technical role unaware it includes `export_all`.
2. An admin requests and self-approves superuser privileges.
3. An approver transferred departments yet remained in the approval list.
4. A request was approved for tenant A yet the worker provisioned tenant B.
5. A ticket was approved before Leaver, and a job retry granted the role post-Leaver.
6. An approval expired yet the entitlement remained beyond its deadline.
7. A reviewer decided REVOKE yet the SaaS connector did not execute it.
8. Email/chat approvals fail to clearly prove content and approver identity.
9. PAM/JIT privileges activated without justification or post-use review.
10. Approval policy edited post-decision makes it impossible to tell which rule applied.
11. Workflow stores only final status, losing history of REJECTED followed by override.
12. Audit exports leak tokens or sensitive HR data.

**The goal** is not creating more paperwork, but producing **trustworthy, rightly scoped, traceable evidence tied to effective access**.

## 4. IAM Decisions Commonly Requiring Approval Evidence

| Action | Potentially Suitable Approving Subject | Key Evidence |
|---|---|---|
| Granting business role | Line manager or business owner | Duties, effective dates, role scope |
| Reading/exporting sensitive data | Data/resource owner | Data classification, tenant, rationale |
| IdP/cloud admin roles | Security/PAM owner per policy | Risk, SoD, MFA/step-up, TTL |
| Adding member to privileged group | Independent role/group owner | User, group ID, effective permissions |
| Creating OAuth client secret/API key | Service owner, security policy | Workload purpose, scope, issuer |
| Modifying RBAC/ABAC/PBAC policy | Policy owner/change authority | Version, diff, impact analysis |
| Mover keeping old access temporarily | Old/new business owner | Multiple assignments, expiry |
| Leaver exception | Authority designated by policy | Legal/operational basis, controls |
| Approving SCIM remediation | Target system owner | Target, account, operation, verification |
| Access recertification KEEP | Manager/data/role owner | Actual permissions, rationale still needed |
| Access recertification REVOKE | Authorized reviewer | Revoke decision + task/target evidence |
| Break-glass | Emergency policy, independent post-review | Incident, session, privilege, post-review |
| Non-human account owner transfer | Service owner/technical authority | Workload continuity, credential risk |
| Audit retention/trust change | Governance/security authority | SoD, retention policy, signed change |

**Not every low-risk task requires human click-approval.** Policy may allow **controlled auto-approval**, provided **rule/version, input data, risk limits, and system decision** are proven.

## 5. Roles: Requester, Approver, Owner, Executor

| Role | Meaning | Example |
|---|---|---|
| **Requester** | Person/workflow initiating the need | Manager submits role grant request |
| **Beneficiary / subject** | Identity receiving or losing access | Employee Linh |
| **Approver** | Person authorized to confirm/reject the need | Data Owner |
| **Role/resource owner** | Person accountable for the permission or data | Finance Controller |
| **Delegate** | Person acting for approver within delegated scope | Authorized deputy |
| **Policy decision point (PDP)** | Engine evaluating whether permitted | IAM policy service |
| **Executor** | Admin or worker executing commands | `iga-scim-worker` |
| **Target authority** | System storing actual permission state | SaaS/Directory/PAM |
| **Verifier/reconciler** | Reads back state and records evidence | Reconciliation worker |
| **Auditor** | Inspects evidence with appropriate read rights | Internal Audit/Security |

### 5.1. Do Not Collapse Everything into actor=system

When automation executes:

```text
requested_by = I-2001
approved_by  = I-3100
decision_by  = POLICY-ENGINE-v12
executed_by  = NHA-SCIM-WORKER
beneficiary  = I-1042
target       = finance-saas / acct-1042
```

These principals **cannot substitute for one another**. A bot's creator is also not automatically accountable for every operation the bot performs today.

## 6. Evidence of the Originating Request (Request Evidence)

A request needs enough information for the approver to understand **what change they are approving**.

At minimum:

- `request_id`, action type: GRANT/REVOKE/MODIFY/EXCEPTION.
- `requester_identity_id`, `beneficiary_identity_id`.
- `target_system_id`, `target_account_id`, and `tenant_id`.
- Role/entitlement/permission ID, **version**, resource/action scope.
- Business justification and related duties.
- Start/end times or expiration conditions.
- Current entitlements and grant paths when helpful.
- Risk tier, sensitive data, SoD findings.
- Source event/ticket/JML assignment ID if present.
- Request creation timestamp and policy/context snapshot.
- Supporting documents with **protected references**, never attaching secrets.

### 6.1. Requests Must Not Be Ambiguous

```text
Poor: Grant Finance access to Linh.
Good: Grant finance_report_reader@v3 to I-1042,
      target reports-saas, tenant-company/project-F,
      action report:read, from 08:00 Nov 25 to 18:00 Nov 30,
      reason=MONTH_END_CLOSING, request=AR-00123.
```

Not every technical field must clutter the UI at once, yet **the decision must bind to an identifiable subject and scope**.

## 7. Evidence of Approver Identity and Session

An approval click has value only if the actor is authenticated and linked accurately.

Useful fields:

| Field | What It Proves |
|---|---|
| `approver_identity_id` | Stable principal making the decision |
| `issuer_id` / `tenant_id` | Which source/tenant the identity belongs to |
| `authn_session_ref` | Reference to the authenticated session |
| `authn_time` | Authentication timestamp |
| `auth_method_context` | Authentication method/assurance satisfied |
| `mfa_satisfied` | MFA condition met per policy |
| `step_up_event_ref` | Step-up for privileged decisions if required |
| `client_app_id` | Portal/CLI/API used to approve |
| `decision_channel` | UI, workflow engine, delegated API |
| `decision_at` | When the person/engine finalized the decision |

### 7.1. MFA Alone Does Not Grant Approval Authority

An approver with strong MFA who **is not the data owner** still cannot authorize exporting sensitive reports. Conversely, an authorized data owner whose session lacks required assurance may need step-up authentication.

### 7.2. Do Not Store Secrets as Evidence

Never log OTPs, recovery codes, passkey private keys, access tokens, refresh tokens, or cookies. Store **verification evidence** and session/event references, not reusable credentials.

## 8. Checking Approver Authority at Decision Time

A person is permitted to approve only when policy recognizes their authority over that **action type and resource**.

Examples:

- Manager approves business need for direct reports.
- Data Owner approves data exports in their managed domain.
- Application Owner understands technical application roles.
- Privileged Access Owner/Security reviews admin roles.
- Service Owner approves scope for NHA/workloads.
- HR/VMS sponsor confirms contractor/guest relationship validity.

### 8.1. Context to Check

```text
is_valid_approver =
    approver.status == ACTIVE
    AND approver.authority.includes(resource, action)
    AND delegation.valid_at(decision_time)
    AND NOT violated_separation_of_duties(...)
    AND required_authentication_assurance_met
```

This is a **conceptual formula**. Actual logic depends on policy and multiple approval stages.

### 8.2. Evidence of Authority

Record **approver role/authority source**, organizational assignment, role ownership version, delegation ID, and policy version at decision time. An email title alone does not prove approval authority.

## 9. Delegated Approval: Bounded Delegation

An approver may delegate reviews when on leave or traveling.

A valid delegation needs:

- `delegation_id`, delegator, and delegatee.
- Scope: applications, roles, resources, tenants, and actions.
- `valid_from` / `valid_until`.
- Prohibition on sub-delegation.
- SoD and self-approval rules still apply.
- Approver/delegator remains active per policy.
- Auditing of delegation creation, modification, revocation, and usage.

### 9.1. Do Not Delegate Broader Than Original Authority

A manager authorized to approve read-only roles cannot empower someone else to approve `production_superadmin` via a blanket "delegate all" action.

### 9.2. Delegation Expiring Between Request and Decision

If delegation expires **before the decision is finalized**, never rely on a stale snapshot to permit it. If delegation expires **after a valid approval was recorded**, evaluate separately under policy whether the decision remains valid at execution time.

### 9.3. Never Auto-Approve When Responsible Approvers Are Absent

When no valid approver is available, workflows should **re-route, escalate, or time out safely**, never default to APPROVED.

## 10. Separation of Duties (SoD) and Anti-Self-Approval

**SoD** prevents one principal from controlling multiple sensitive steps that create conflicts of interest.

Examples to block:

- Requester self-approving their own admin role.
- Person creating a vendor and approving payment if policy forbids it.
- Admin altering policy then approving access under the loosened policy.
- Exception approver also serving as sole compliance verifier.
- Delegates used to bypass SoD.

### 10.1. SoD Checked at Multiple Points

1. When selecting approvers.
2. When a user opens the decision screen.
3. When the decision is durably recorded.
4. When the provisioning command executes.
5. When actual permissions are reconciled.

SoD can be **static** (never holding two roles simultaneously) or **dynamic** (never performing two steps in the same transaction), depending on the system.

### 10.2. Evidence Must Record Denied Decisions Too

An `APPROVAL_DENIED_BY_SOD` event has investigative value. Never record it as if the approver consented, and never delete failed attempts from the audit trail.

## 11. Selecting Approvers by Risk and Permission Type

| Permission / Situation | Appropriate Reviewer | Priority Evidence Points |
|---|---|---|
| Low-risk baseline business role | Auto rule/manager if policy allows | Approved rule/version, input context |
| Sensitive data export | Independent data owner | Data classification, resource scope |
| IAM/IdP admin role | Privileged authority/Security | Step-up, SoD, PAM policy |
| Cloud production admin | Cloud resource owner + security per policy | Environment, TTL, impact |
| Contractor guest | Sponsor + resource owner if needed | Contract end, tenant, expiry |
| Service account API credential | Service owner/target owner | Workload identity, action/scope |
| RBAC/ABAC policy change | Policy owner/change control | Diff, tests, blast radius |
| Emergency break-glass | Emergency mechanism + post-review | Incident, time bound, session |
| Recertification KEEP | Manager/role owner | Effective permissions, justification |
| Recertification REVOKE | Authorized owner/reviewer | Decision, remediation, readback |

**Not every manager understands technical entitlements.** UIs and evidence must present business roles, effective permissions, tenants, and sensitivity, or split into multi-tier reviews.

## 12. Multi-Stage Approvals, Quorums, and Ordering

A sensitive access request may require:

1. Manager confirms **business necessity**.
2. Data Owner confirms **access to data**.
3. Security confirms **risk and SoD**.
4. PAM/Platform confirms **privileged provisioning method**.

### 12.1. Sequential and Parallel

```mermaid
flowchart TD
    R["Access request + risk/context snapshot"] --> M["Manager: business necessity"]
    M -->|REJECT| D["REJECTED + evidence"]
    M -->|APPROVE| A{"Risk policy"}
    A -->|Standard| P["Final policy recheck"]
    A -->|Sensitive| O["Data/resource owner"]
    A -->|Privileged| S["Security / PAM approval"]
    O -->|APPROVE| P
    S -->|APPROVE| P
    O -->|REJECT| D
    S -->|REJECT| D
    P -->|VALID| C["Issue scoped command"]
    P -->|STALE or DENY| X["Re-evaluate / stop"]
    C --> T["Target provisioning"]
    T --> V["Readback and verify"]
```

Some systems require **all approvers (AND)**, others a **k-of-n** quorum or two independent branches. Define precisely rather than applying "at least one APPROVE" everywhere.

### 12.2. Evidence per Stage

Each stage has `stage_id`, policy/approver selection, decision, decision time, comment/reason, and outcome. The final decision must record **which mandatory stages completed** at the matching version.

### 12.3. Never Merge Decisions Across Distinct Requests

When a request's resource/scope is edited after stage one, prior approvals may **no longer bind to the new content**. Workflows must invalidate/re-request properly, never combining request A's approval onto request B.

## 13. Lifecycle of an Approval Decision

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PENDING_REVIEW: Eligible reviewer assigned
    PENDING_REVIEW --> NEEDS_INFO: Insufficient context
    NEEDS_INFO --> PENDING_REVIEW: Request clarified
    PENDING_REVIEW --> APPROVED: Authorized decision
    PENDING_REVIEW --> REJECTED: Rejection
    PENDING_REVIEW --> WITHDRAWN: Requester withdraws
    PENDING_REVIEW --> EXPIRED: Deadline passed
    APPROVED --> READY_FOR_EXECUTION: Final policy/JML recheck
    APPROVED --> SUPERSEDED: Request/role/relationship changed
    READY_FOR_EXECUTION --> DISPATCHED: Provisioning or revocation task
    DISPATCHED --> APPLIED: Target acknowledges
    APPLIED --> VERIFIED: Readback matches
    DISPATCHED --> UNKNOWN: Timeout or unclear state
    UNKNOWN --> VERIFIED: Readback confirms
    UNKNOWN --> REMEDIATION_REQUIRED: Mismatch
    REJECTED --> [*]
    WITHDRAWN --> [*]
    EXPIRED --> [*]
    SUPERSEDED --> [*]
    VERIFIED --> [*]
```

**Illustrative state machine**, not standard statuses for every product. Approval workflows may support editing, withdrawing, expiring, reopening, escalation, and exceptions per policy.

### 13.1. Never Overwrite History

If a request is APPROVED then WITHDRAWN prior to provisioning, preserve **both events** and the current status. Never edit the historical decision row to say "never approved".

## 14. Reference Architecture for Managing Approval Evidence

```mermaid
flowchart TD
    HR["HRIS / VMS: JML, assignment"] --> IAM["Identity graph / IAM policy"]
    IDP["IdP / SSO / MFA"] --> AUTHN["Approver session assurance"]
    IAM --> PORTAL["Access request / Review portal"]
    AUTHN --> PORTAL
    CATALOG["Role/data/service catalog + owners"] --> PORTAL
    PORTAL --> ROUTER["Approver routing / SoD checks"]
    ROUTER --> DEC["Decision events: approval evidence"]
    DEC --> RECHECK["Execution-time policy + JML recheck"]
    RECHECK --> OUTBOX["Transactional desired-state + task outbox"]
    OUTBOX --> PROV["SCIM/API/PAM/Directory connector"]
    PROV --> TARGET["Target effective access"]
    TARGET --> VERIFY["Readback / reconciliation"]
    DEC --> AUD["Protected audit/evidence store"]
    RECHECK --> AUD
    PROV --> AUD
    VERIFY --> AUD
    AUD --> SIEM["Detection / reporting / auditors"]
```

### 14.1. Evidence and Provisioning Tasks Can Reside in Separate Systems

All components need not share one database. What matters is that **source events, request IDs, decision IDs, correlation IDs, immutable history, policy versions, and target verification references** link together cleanly.

## 15. Data Schema for Approval Evidence

| Group | Reference Fields | Meaning |
|---|---|---|
| Request | `request_id`, `request_version`, `submitted_at` | Identify the request |
| Subject | `beneficiary_id`, `relationship_id`, `tenant_id` | Affected person or workload |
| Scope | `resource_id`, `role_id`, `role_version`, `action` | Exact permission |
| Reason | `justification_ref`, `reason_code` | Business basis |
| Initiator | `requester_id`, `request_source` | Who initiated |
| Decision | `approval_id`, `stage_id`, `decision` | Which decision |
| Approver | `approver_id`, `authority_ref`, `delegation_id` | Authority |
| Session | `authn_event_ref`, `step_up_ref` | Actor assurance |
| Policy | `policy_id`, `policy_version`, `sod_result` | Applied rules |
| Times | `decided_at`, `valid_from`, `expires_at` | Validity |
| Governance | `exception_id`, `compensating_controls` | Bounded exceptions |
| Execution | `task_id`, `operation_id`, `target_system_id` | Execution |
| Verification | `verified_at`, `evidence_ref`, `coverage` | Observed effect |
| Integrity | `event_id`, `record_version`, `integrity_ref` | Traceability and verification |
| Linkage | `correlation_id`, `causation_id`, `source_event_id` | Business chain |

**A schema should never require fields storing raw passwords, OTPs, tokens, private keys, or ID document copies just because "audit needs all data".**

## 16. JSON Example of an Approval Decision

```json
{
  "event_id": "APP-EVT-2026-1123-091",
  "schema_version": "1.0",
  "event_type": "ACCESS_APPROVAL_DECIDED",
  "correlation_id": "CORR-AR-0191",
  "request_id": "AR-0191",
  "request_version": 3,
  "stage_id": "DATA_OWNER_REVIEW",
  "decision": "APPROVED",
  "decided_at": "2026-11-23T09:15:00Z",
  "approver": {
    "identity_id": "I-3100",
    "tenant_id": "tenant-company",
    "authority_ref": "DATA-OWNER-FINANCE-v4",
    "delegation_ref": null,
    "authn_event_ref": "AUTH-EVT-441",
    "step_up_ref": "STEPUP-055"
  },
  "request": {
    "requester_id": "I-2001",
    "beneficiary_id": "I-1042",
    "target_system_id": "reports-saas",
    "target_account_id": "reports-user-1042",
    "tenant_id": "tenant-company",
    "entitlement_id": "finance_report_exporter",
    "entitlement_version": "v3",
    "resource_scope": "finance/project-f",
    "operation": "GRANT",
    "valid_until": "2026-11-30T18:00:00Z",
    "justification_ref": "BUSINESS-CASE-221"
  },
  "checks": {
    "policy_id": "FINANCE-EXPORT-ACCESS",
    "policy_version": "v12",
    "sod_result": "PASS",
    "subject_relationship_status": "ACTIVE"
  },
  "result": "APPROVAL_RECORDED",
  "provisioning": {
    "status": "NOT_YET_DISPATCHED",
    "verification_ref": null
  }
}
```

This is **fictional data** and an **illustrative schema**, not a mandatory standard. The event records **approval saved**, not `ACCESS_VERIFIED`. Do not store `Authorization` headers or session proof token contents.

## 17. Evidence Must Bind to Request Snapshot and Version

An approval only carries meaning for **the exact content the approver saw**.

Example:

```text
Request v1: role=report_reader, scope=project-P1
Approver: APPROVED v1

Request v2: role=report_exporter, scope=all_projects
Action: requester edited before provisioning

Required behavior:
  Re-evaluate/re-approve v2 according to policy.
  Do not reuse v1 approval for expanded entitlement.
```

### 17.1. Snapshot Should Include

- Role/entitlement definition version.
- Exact scope/resource/tenant.
- Effective permission summary and risk tier.
- Policy/approval workflow version.
- SoD status.
- Identity/HR relationship and authority source version.
- Requested start/end, business purpose.
- List of mandatory stages.

### 17.2. Snapshot Does Not Replace Current-State Checks

Snapshots preserve **what was approved**. Prior to execution, check **authoritative current state**; old approvals cannot retain access after Leaver or when policy now forbids it.

## 18. Policy Version and "Valid Under Which Rule?"

A decision may be valid on Nov 1 under `POLICY-v5`, yet on Nov 15 policy changes to `v6` forbidding that role.

Admin evidence must store:

1. `policy_id` and `policy_version` at request/decision time.
2. Input attributes and SoD/role mapping versions at that time.
3. Rules handling **policy change before execution**.
4. Source of truth for current JML state.
5. Who modified the policy and policy change approvals/audits.
6. Mechanisms triggering re-review if entitlements/risk change.

### 18.1. Do Not Assume All Old Approvals Turn "Invalid" Upon Policy Change

Policies may contain explicit **grandfathering/transition rules**. However, systems must evaluate **approved transition conditions**, rather than arbitrarily continuing to reuse old approvals.

### 18.2. Role–Permission Mappings Have Large Blast Radii

A role `finance_reader` may be expanded with `report:export` after users already hold the role. Old approvals for the read-only role version **do not prove approvers consented to the new export permission**. Impact analysis and role governance are needed.

## 19. Approval Expiry, Validity, and Time-Bound Access

An approval may have an **execution window**, while the provisioned entitlement has its own **access expiration**.

| Timestamp | Meaning |
|---|---|
| `requested_at` | Request created |
| `decided_at` | Approver decided |
| `approval_expires_at` | After this milestone, approval cannot be used to execute if policy requires |
| `access_valid_from` | Access starts being permitted |
| `access_expires_at` | Access must expire |
| `task_dispatched_at` | Connector invoked |
| `target_applied_at` | Target confirmed update |
| `verified_at` | Permissions read back |
| `exception_expires_at` | Exception expired |

### 19.1. Avoid "Approve Once, Use Forever"

An approval for production access during an on-call shift must not become justification to re-grant access months later simply because the ticket still reads APPROVED.

### 19.2. Entitlement Expiration Requires Enforcement

Recording `access_expires_at` on a form without a revocation job or PEP policy enforcing expiry leaves access active. Evidence must link **expiration trigger → revoke task → target readback**.

## 20. APPROVE, REJECT, REQUEST_INFO, WITHDRAW, and EXCEPTION

| Decision | Meaning | Evidence to Record |
|---|---|---|
| **APPROVE** | Consented within defined scope and conditions | Authority, scope, reason, timestamps |
| **REJECT** | Disallowed requested need | Reviewer, reason code, context |
| **REQUEST_INFO** | Insufficient data to decide | Missing fields, provider, deadline |
| **WITHDRAW** | Request retracted by authorized subject | Actor, time, provisioning state |
| **EXPIRE** | Review/request timed out undecided | Deadline, escalation, outcome |
| **DELEGATE** | Bounded transfer of review duty | Delegation authority and validity |
| **EXCEPTION_REQUEST** | Requesting allowance outside standard policy | Risk/compensating controls/expiry |
| **AUTO_APPROVE** | System rule decides within bounds | Rule ID/version, inputs, outcome |
| **OVERRIDE** | Bypassing normal process when allowed | Emergency authority, reason, and post-review |

### 20.1. Silence Is Not Consent

A non-responsive reviewer before deadline **should not automatically convert to APPROVE** unless an explicit policy-defined and risk-appropriate default exists. For sensitive access, the safe approach is typically escalation/deny pending review.

### 20.2. REJECT Also Requires Auditing

Repeated denied attempts to request privileged roles can be an investigative behavioral signal. Do not log only successful approvals.

## 21. Approval Evidence in the Joiner Lifecycle

When someone joins an organization, systems may create identities and grant baseline roles per policy, then require approval for extra access.

### 21.1. Evidence Chain

```text
HRIS_JOINER_CONFIRMED
  -> IDENTITY_PROOFED
  -> IAM_ACCOUNT_CREATED
  -> BASELINE_ACCESS_RULE_EVALUATED
  -> SENSITIVE_ROLE_REQUESTED
  -> MANAGER_APPROVED
  -> DATA_OWNER_APPROVED
  -> SOD/POLICY_RECHECK_PASSED
  -> SCIM_ROLE_GRANT_DISPATCHED
  -> TARGET_ROLE_PRESENT_VERIFIED
```

### 21.2. Does Auto-Provisioned Baseline Need Approval Evidence?

Per-account human approval is not strictly needed if policy approved auto-provisioning. Yet you must prove **baseline rule/version**, HR assignment, effective date, desired entitlements, and verification. This is **policy-driven approval/authorization evidence**, never fabricated as a manual manager sign-off.

### 21.3. Pre-Hire Accounts Do Not Automatically Grant Production Access

An account created before the start date may solely support device preparation. Approval evidence for business permissions must bind to the **effective date**, rather than using account existence as justification to grant everything early.

## 22. Approval Evidence in the Mover Lifecycle

Mover changes positions, departments, projects, or relationship types, typically requiring **granting new roles and removing old roles**.

```text
Before: sales_report_exporter
After:  finance_report_reader

Actions:
  REVOKE sales_report_exporter
  GRANT finance_report_reader
```

### 22.1. Retaining Old Access Temporarily

If an employee needs a seven-day handover, a policy-compliant request may retain old access temporarily. The approval must record **old role, resource scope, business justification, owner, new end date, SoD check, and post-expiry revocation task**.

### 22.2. Never Swap Roles Silently While Keeping Approvals

If the original request approved `finance_reader` yet the task runs `finance_admin` due to wrong mapping, this is **scope escalation**, which must be blocked and logged as a finding.

### 22.3. Multi-Assignment

One person can validly work on two projects. When one assignment ends, access still grounded in the other assignment should not be blindly deleted. Evidence must show **grant provenance** and which relationship is certified.

## 23. Approval Evidence in the Leaver Lifecycle

When HRIS/VMS/sponsor confirms a Leaver, access removal must trigger per policy and effective time.

### 23.1. Do Not Wait for Approval to Perform Mandatory Revocations

An authenticated Leaver event can serve as **sufficient authority to auto-revoke** accounts/roles/tokens per policy. Do not build workflows forcing a manager to "approve revoking access" that stall offboarding.

Required evidence:

- Source Leaver event ID/effective time.
- Identity/relationship IDs, target accounts.
- Policy driving disable/revoke.
- IdP/SCIM/PAM/token/session tasks.
- Readback results and scope.
- Open exceptions with owners and expiries.

### 23.2. What If Access Must Be Retained Post-Leaver?

Only via a **policy-permitted exception mechanism**, with clear authority, minimal scope/TTL, compensating controls, and independent audit. Pre-departure employment approvals **do not automatically extend** past relationship end.

### 23.3. Blocking Stale Approvals

```text
08:00  Manager approves finance_reader
09:00  HRIS confirms Leaver effective immediately
09:05  Old provisioning worker attempts grant
Expected: DENY / SUPERSEDED, not GRANT.
```

Workers must verify **current state** prior to execution, even when the earlier approval was genuine.

## 24. Access Requests: Evidence from Request to Provisioned Access

An access request can traverse multiple actors and systems.

```mermaid
sequenceDiagram
    autonumber
    participant R as Requester
    participant I as IAM / IGA
    participant A as Approver
    participant P as Policy / SoD
    participant C as Provisioning connector
    participant T as Target app
    participant E as Evidence store
    R->>I: Request role + scope + expiry
    I->>E: REQUEST_SUBMITTED
    I->>P: Evaluate approver route/risk
    P-->>I: Required reviewers + policy version
    I->>A: Display versioned request context
    A->>I: APPROVE with reason
    I->>E: APPROVAL_RECORDED
    I->>P: Recheck policy + JML current state
    P-->>I: PERMIT for scoped execution
    I->>C: Grant task with correlation ID
    C->>T: SCIM / target API
    T-->>C: Applied / unknown
    C->>T: Readback effective entitlement
    T-->>C: Current state
    C->>E: TARGET_VERIFIED or exception
```

### 24.1. Do Not Treat a Closed Ticket as Provisioned Access

A workflow ticket may read DONE while target SCIM does not yet reflect the permission. Evidence must cover **target operations and verification** rather than just approval outcomes.

## 25. Access Review and Recertification: Attestation Evidence

In recertification, reviewers confirm **whether existing permissions remain appropriate**, rather than approving new grant requests.

| Review Decision | Required Evidence | Subsequent Action |
|---|---|---|
| **KEEP** | Effective permissions, role/scope, reviewer, rationale, snapshot | Time-bound attestation |
| **REVOKE** | Permission no longer needed, grant source, reason | Target revoke + readback |
| **MODIFY** | Scope/role needing adjustment | Remove old access, grant justified new access |
| **INVESTIGATE** | Missing/conflicting data | Owner, deadline, additional checks |
| **EXCEPTION** | Special access kept with time limit | Independent approval, compensating controls |

### 25.1. Do Not Treat High KEEP Counts as Strong Evidence

A reviewer clicking KEEP on thousands of rows without understanding the roles may be **rubber-stamping**. Display effective permission sets, reliable access usage, risk, manager/owner, and Mover history.

### 25.2. Review Snapshots and Latest State

Reviewers need to know **which snapshot** they inspected. Yet before executing REVOKE/MODIFY or relying on KEEP, systems must reconcile against **current JML/policy/role versions** to avoid stale decisions.

## 26. Privileged Access, PAM, and JIT Approval Evidence

Production admin permissions may require **time-bound requests, step-up auth, independent approvals, and session audits**.

### 26.1. Distinguishing Stages

| Stage | Evidence |
|---|---|
| Role **eligible** | Who qualifies to request JIT privileges |
| Role **activation requested** | Who requested, resource, purpose, TTL |
| Role **activation approved** | Authority, scope, SoD, step-up |
| Role **activated** | Target/PAM confirms active state |
| **Privileged session started** | Session/broker reference |
| **Session ended** | Session terminated per mechanism |
| **Privilege expired/revoked** | Policy TTL and target readback |

APPROVED does not prove a session opened; PAM session ENDED does not automatically prove **API key checkouts or independently assigned rights** were revoked.

### 26.2. Break-Glass

Emergency access may bypass full pre-approval if policy allows. Evidence must record **incident, actor, scope, timestamps, alerts, and independent post-review**. Never fabricate a pre-approval timestamp when only post-use review occurred.

## 27. Non-Human Accounts and Service Identity Approval Evidence

NHAs/workloads may require cloud permissions, API keys, mTLS certificates, DB roles, and vault secrets.

### 27.1. Who Approves?

- Business/service owner confirms the workload retains purpose.
- Target/data owner confirms resource/action scope.
- Security/Platform evaluates trust/credentials/risk.
- Privileged governance enforces SoD/JIT per policy.
- Automation can apply **preapproved rules**, avoiding email approvals for each short-lived token.

### 27.2. Evidence for Credential Issuance

```text
service_identity_id = svc-report-sync
request            = Issue API credential for reports API
scope              = report:read, tenant-company
approved_by        = service-owner and resource-owner
credential_ref     = prod/report-sync/client-key-v3
issued_by          = trusted-issuer
result             = ISSUED, not "all access verified"
```

**Never include API keys, passwords, private keys, or bearer tokens in evidence.** Store credential refs, versions, issuers, scopes, and expiration dates.

### 27.3. Owner Mover/Leaver

When an engineer managing an NHA leaves, evidence must prove **personal admin permissions were revoked**, service ownership transferred validly, and potentially exposed credentials were evaluated/rotated. Never blindly delete valid production workloads.

## 28. IdP, MFA, SSO, and Approval Sessions

Approval portals typically use IdP/SSO, yet **successful login** is only one part of a decision.

| Component | Role in Approval Evidence | Does Not Prove on Its Own |
|---|---|---|
| **IdP** | Identity, auth event, account status | Approver has authority over the resource |
| **SSO/SAML/OIDC** | Session or claims from auth flow | Request content was viewed/approved |
| **MFA/step-up** | Assurance for sensitive actions | Decision does not violate SoD |
| **RBAC** | Admin/approver role | Delegation remains valid |
| **ABAC/PBAC** | Scope, risk, tenant, and policy conditions | Target actually granted/removed rights |
| **SCIM/API** | Provisioning/remediation | Approval was valid |
| **PAM** | Privileged activation/session evidence | Other privileged paths were revoked |

### 28.1. Do Not Store SSO Tokens as Evidence

Keep protected `authn_event_ref` or `session_ref`; never export raw ID tokens, refresh tokens, or SAML assertions into audit packages.

### 28.2. Revoked Approver Sessions

If an admin is disabled or a session compromised mid-review, systems must **block new decisions and review suspect decisions** per runbooks. Do not infer from HTTP 200 portal logs that every approval was valid.

## 29. SCIM/API: Linking Approval Evidence to Target Provisioning

Example connector post-valid-approval removing a member from a SCIM group:

```http
PATCH /scim/v2/Groups/group-finance-export HTTP/1.1
Host: scim.example.org
Authorization: Bearer <redacted-token>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"target-user-1042\"]"
    }
  ]
}
```

This is an **illustrative example**: targets must support the corresponding SCIM Group PATCH/filter. Raw Authorization headers must never be saved in evidence.

### 29.1. Milestones to Record

```text
REQUEST_APPROVED
  -> IAM_DESIRED_ROLE_REMOVED
  -> SCIM_PATCH_DISPATCHED
  -> SCIM_PATCH_APPLIED
  -> SCIM_GROUP_MEMBERSHIP_ABSENT_VERIFIED
  -> TARGET_EFFECTIVE_PERMISSION_RECHECKED
```

### 29.2. Local Roles May Persist

SaaS apps can have **direct roles, local groups, tokens, or sessions** outside SCIM. Thus approval evidence and remediation packages must state **coverage**, never concluding all access vanished when one membership was removed.

## 30. Approval Evidence and Effective Access: Where Does It End?

Distinguish four evidence tiers:

| Tier | Description | Example |
|---|---|---|
| **Decision evidence** | Authorized person/engine consented | APPROVED + policy version |
| **Command evidence** | IAM dispatched operation | Task/SCIM PATCH dispatched |
| **Target state evidence** | Target returned/read back changed state | Account `active=false` |
| **Effective access evidence** | Access actually constrained within verified scope | Local role absent, API denied per policy |

### 30.1. Do Not Treat APPROVED as the Finish Line

A keep/revoke decision can spawn numerous tasks across IdP, SaaS, PAM, and credential issuers. **The final evidence package must specify verified parts, unverified parts, and next owners.**

### 30.2. Verification Must Be Safe

Never test production permissions using destructive transactions just to see if blocked. Use **read-only access inspection, non-destructive authorization probes, target API readbacks**, and approved checks.

## 31. Stale Approvals, TOCTOU, and Execution-Time Checks

**Time-of-check vs. time-of-use (TOCTOU)** occurs when approved conditions no longer hold at connector execution time.

Example:

```text
09:00 Manager APPROVES production_reader for I-1042
09:03 HRIS marks I-1042 as LEAVER
09:05 Queue worker receives the earlier grant
09:05 Expected: SUPERSEDED / DENY, not GRANT
```

### 31.1. Risk-Reduction Controls

1. Attach `request_version`, `policy_version`, `role_version`.
2. Before GRANT, read current identity relationships/entitlements.
3. Verify approval is not expired/withdrawn/revoked.
4. Check actor authority and SoD conditions if policy requires continuing validity.
5. Verify request still binds to the exact account/tenant.
6. Block grants if role definition changed beyond approved scope.
7. Use optimistic concurrency and idempotency.
8. Mark `SUPERSEDED` when newer JML/policy negates the request.
9. Record an event explaining why execution was blocked.
10. Never replay stale grants after Leaver or service decommission.

### 31.2. Preserve Old Evidence

An old APPROVE decision may be a historical fact **accurate at the time it occurred**; when superseded, emit a new event rather than deleting/altering past facts.

## 32. Retries, Duplicate Approvals, and Concurrency

Common scenarios:

- Approver double-clicks due to slow UI.
- Mobile and web submit the same decision together.
- Approver A approves while Approver B rejects.
- Approval callback redelivered from queue.
- Connector times out then retries.
- Request version edited while reviewer has the form open.

### 32.1. Controls

- Unique `decision_event_id` tied to `request_id + version + stage`.
- Idempotency keys for finalizing decisions where supported.
- State transitions via **compare-and-swap/transactions**.
- Prevent concurrent decisions from leaving conflicting final states.
- Multi-stage workflows explicitly define ALL/ANY/quorum/ordering rules.
- Meaningful retries store new attempts without double-granting.
- On timeout, read back decision/target state before writing/executing further.
- Store audit events **even on conflicting requests** (with privacy controls).

### 32.2. Approval Spam and Social Engineering

Users bombarding multiple approvers hoping someone clicks "yes" is an abuse signal. Apply rate limits, clear owner routing, decision context, and detection; never let an accidental approval bypass SoD.

## 33. Are Email/Chat/Ticket Approvals Sufficient Evidence?

**They can serve as supplemental sources**, yet trustworthiness depends on actor authentication, request binding, content preservation, and anti-spoofing.

### 33.1. Verification Questions

- Does the email address genuinely belong to the approver, or was it spoofed/forwarded?
- Did the approver view the exact **request version and resource scope**?
- Could an email button be mis-clicked/CSRFed/phished?
- Is MFA/step-up required for sensitive access?
- Is the decision recorded in the audit store under a trusted identity?
- Can post-approval ticket edits break the snapshot?
- Are "read" and "consented" clearly distinguished?

### 33.2. Better Implementation Pattern

Send notifications containing a **request reference**, yet require approvers to open an authenticated portal and review **versioned decision context** before deciding high-risk access.

### 33.3. Never Claim Every "Approve" Is a Digital Signature

A click action can produce audit evidence, yet **does not automatically equal a legally non-repudiable digital signature across all jurisdictions**. If formal e-signatures are required, apply relevant standards, key/identity binding, and applicable rules.

## 34. Integrity of Approval Evidence

Approval evidence must resist loss, tampering, or unauthorized deletion.

Control layers:

| Control | Purpose | Limitations |
|---|---|---|
| Append-only events | Preserve decision/transition history | Producers can still send flawed data |
| Transactional outbox | Reduce event loss on DB commit + crash | Still requires duplicate/retry handling |
| Write Once Read Many (WORM) | Restrict altering/deleting evidence in retention | Does not itself prove actor was valid |
| Encryption at rest/in transit | Protect secrets and privacy | Does not replace authorization/immutability |
| Digital signature/MAC | Verify integrity and source in trust model | Requires protecting signing keys |
| Hash chaining | Detect edits to anchored records | Requires external anchor and gap handling |
| Independent audit store | Limit IAM admins altering evidence | Needs SoD and store admin controls |
| Access audit | Log who viewed/exported/edited metadata | Insufficient if event sources are incomplete |

### 34.1. Hashes/Signatures Do Not Prove Approver Authority

A properly signed event from a compromised service can still describe a fake approval. **Authenticate actors, verify authority, policy, SoD, and reconcile against IdP/targets.**

### 34.2. Never Overwrite Historical Decisions

Instead of changing APPROVED to REJECTED in an old record, write `APPROVAL_WITHDRAWN` or `APPROVAL_SUPERSEDED` with causation and timestamp.

## 35. Verifiable Approval Evidence Using Digital Signatures

When high assurance is required, organizations may use **digital signatures on canonical approval payloads** or sign events/batches per policy.

A conceptual design:

```text
approved_payload = canonicalize(
    request_id, request_version,
    approver_id, authority_ref,
    decision, scope, policy_version,
    decided_at, expires_at
)
payload_digest = SHA256(approved_payload)
signature = Sign(approved_payload, approver_or_trusted_service_key)
```

**Not a drop-in production recipe.** Must address:

1. Stable canonical serialization/versioning.
2. Key ownership and signer authentication.
3. Whether keys can be used by delegates/services.
4. Timestamps and time trustworthiness.
5. Key/certificate rotation and revocation.
6. Individual signature vs. recording service signature?
7. Multi-year key storage/verification policies.
8. Cross-system identity and approver authority at signing time.
9. Replay protection preventing reuse on another request/version/scope.
10. Separating legal non-repudiation claims from technical integrity.

### 35.1. Audit Exports Should Include Manifests

Include record IDs, hashes per evidence item, artifact versions, and export timestamps. Never include private signing keys or raw secrets in packages.

## 36. Data Minimization, Privacy, and Retention

Approval evidence can hold HR data, business justifications, sensitive resources, and admin structures.

### 36.1. Store Only What Is Needed

- Stable identity IDs and role/resource references.
- Request reason codes and justification sufficient for review.
- Policy/authority versions and evidence references.
- Timestamps, outcomes, TTLs, SoD results.
- Target verification references.

Avoid storing:

- Passwords, OTPs, recovery codes, API keys, client secrets, private keys.
- Raw access/refresh tokens, SAML assertions, cookies.
- ID photos, biometrics, or unneeded HR files.
- Full sensitive reports the user requested to read.
- Full request/response payloads containing secrets.

### 36.2. Retention

There is no universal year count fitting every organization. Set retention per **internal policy, applicable laws/contracts, audit purpose, data sensitivity, and legal hold**.

- Maintain separate retention for search indexes and archives.
- Control who can export/decrypt/read.
- Audit export/read actions on sensitive records when needed.
- Allow deletion/retention edits only with proper authority and SoD.
- Never use WORM to justify retaining PII indefinitely.
- Protect backups and avoid restoring unlawfully altered evidence versions.

## 37. Evidence Package: From Request to Audit

An **approval evidence package** for a grant/revoke may contain:

```text
EVIDENCE_PACKAGE AR-0191
  01 Request snapshot v3
  02 Subject and target identity correlation
  03 Risk + effective entitlement snapshot
  04 Approver routing rule and authority proof
  05 Manager approval event
  06 Data owner approval event
  07 SoD and policy version evidence
  08 Execution-time JML/policy recheck
  09 Desired-state commit/outbox event
  10 Connector operation and target API reference
  11 Target readback/verification evidence
  12 Exception, remediation, or expiry evidence
  13 Integrity/retention/export manifest
```

### 37.1. Not Every Package Needs All 13 Parts

An auto-approved low-risk role lacks manager/data-owner stages. A rejected request lacks execution/verification. Packages must reflect **steps that actually occurred and non-applicable steps**, never inventing fake approvals to "fill the form".

### 37.2. Overall Package Status

- `APPROVAL_COMPLETE`: required decisions valid.
- `PROVISIONING_PENDING`: no target outcome yet.
- `VERIFIED`: meets evidence requirements within scope.
- `PARTIALLY_VERIFIED`: targets/roles/sessions remain unverified.
- `REJECTED/SUPERSEDED`: grant not executed.
- `UNVERIFIED`: insufficient evidence, owner and action plan assigned.

## 38. Java/Spring: Recording Approval Decisions Safely

A Java backend may have a service handling approvals. Do more than log HTTP 200: check **request version, actor authority, SoD, and persist evidence durably**.

### 38.1. Pseudocode

```java
// PSEUDOCODE: business illustration, not directly compilable SDK/code.
public final class ApprovalService {
    private final RequestRepository requests;
    private final ApprovalPolicy policy;
    private final EvidenceOutbox evidenceOutbox;

    @Transactional
    public ApprovalResult approve(
            String requestId,
            long expectedVersion,
            ActorContext actor,
            String reasonCode) {

        AccessRequest request = requests.loadForUpdate(requestId);

        if (request.version() != expectedVersion) {
            throw new StaleRequestException();
        }

        PolicyDecision check = policy.evaluateApprover(
            actor, request, "APPROVE"
        );
        if (!check.permitted()) {
            // DENIED event requires separate durable mechanism if transaction rolls back.
            throw new AccessDeniedException();
        }

        ApprovalEvent event = ApprovalEvent.builder()
            .eventType("APPROVAL_RECORDED")
            .requestId(requestId)
            .requestVersion(expectedVersion)
            .approverIdentityId(actor.identityId())
            .authorityRef(check.authorityReference())
            .policyVersion(check.policyVersion())
            .decision("APPROVE")
            .reasonCode(reasonCode)
            .correlationId(request.correlationId())
            .build();

        requests.recordDecision(requestId, event);
        evidenceOutbox.append(event);
        return ApprovalResult.RECORDED_NOT_PROVISIONED;
    }
}
```

### 38.2. What Production Code Needs

- Validate session/MFA/step-up from trusted authentication context.
- Check permissions right before commit, not only when rendering UI.
- Atomic state transitions/version guards.
- Persist rejected/denied attempts via a mechanism **immune to transaction rollback**.
- Never trust client request bodies for `approver_identity_id`.
- Never log secrets in comments/logs.
- Multi-stage/quorum and delegation/scope per policy.
- Executing outbox workers must **recheck current JML/role/policy**.
- Error handling, idempotency, and race controls.
- Readback and remediation workflows decoupled from approval recording.

## 39. KPIs and Quality Controls for Approval Evidence

| Metric | Question |
|---|---|
| **Evidence completeness** | How many decisions have full approver/scope/reason/policy/version? |
| **Approver authority coverage** | How many approvals are proven to have authorized approvers? |
| **SoD violation prevention** | How many self-approvals/conflicts were blocked? |
| **Stale approval blocked** | How many old grant jobs were blocked due to JML/policy? |
| **Approval-to-execution latency** | Delay from decision to connector operation |
| **Verified provisioning rate** | % approved grants with matching target readback |
| **Verified revocation rate** | % REVOKE decisions executed and verified |
| **Expired approval reuse count** | How many expired approvals were misused? |
| **Delegation validity exceptions** | How many actions used expired/out-of-scope delegates? |
| **Privileged approval coverage** | % PAM/JIT/break-glass with required evidence |
| **Rubber-stamping signals** | Anomalous volume/speed of KEEP decisions needing investigation |
| **Missing source version** | Decisions lacking role/policy/request snapshots |
| **Evidence integrity checks** | Do hash/signature/archive checks pass? |
| **Export/retention compliance** | Evidence protected, retained/deleted per policy |
| **Leaver residual-access age** | When post-Leaver residual access is resolved |
| **Unverified target rate** | How many decisions still lack target results |

### 39.1. Do Not Optimize Solely for APPROVE Rate

A 100% approval rate at high speed can signal **rubber-stamping**, not success. Measure **decision quality, properly scoped access, verified revokes, and target coverage**.

### 39.2. Metrics Need Standardized Denominators

For instance, `verified_grant_rate = verified_grants / applicable_approved_grants`. Do not manipulate denominators with rejected/withdrawn requests, and segment by risk tier/target capability.

## 40. End-to-End Scenario: Finance Report Export Access

Suppose an organization runs HRIS, IdP/SSO, IAM/IGA, a data catalog, a reporting app using SCIM, and PAM for admin access.

### 40.1. Day 1 — Request and Approval

Linh is in Finance and needs to export reports during month-end close:

```text
request=AR-0191
beneficiary=I-1042
entitlement=finance_report_exporter@v3
resource=finance/project-f
tenant=tenant-company
expires_at=2026-11-30T18:00:00Z
reason=MONTH_END_CLOSING
```

The manager confirms duties. The Data Owner reviews the permission set, scope, and SoD, deciding APPROVE after MFA step-up. IAM stores decision events bound to request v3.

### 40.2. Day 2 — Provisioning

The workflow checks current-policy/JML and sends SCIM/API. Target reports applied; reconciliation reads back the exact scoped role. Evidence package reaches `VERIFIED` for that specific grant.

### 40.3. Day 5 — Mover Changes Basis

Linh transfers to a team no longer needing Finance exports. HRIS sends a Mover event. Policy requires early revocation. The prior approval is **historical evidence**, yet does not permit continuing unauthorized exports. IAM sends revoke, SaaS group membership is removed, yet a direct local grant persists.

### 40.4. Day 5 — Partial Remediation

Evidence records `SCIM_MEMBER_REMOVED` yet `LOCAL_ROLE_PRESENT`, opening a task for the Application Owner. Do not report `ACCESS_REVOKED_VERIFIED` until the local role is removed and read back properly.

### 40.5. Day 7 — Service Owner Changes

The engineer who configured the integration leaves. IAM removes personal admin rights, updates the NHA owner, and evaluates rotation for known credentials; does not delete the still-valid integration.

### 40.6. Lessons Learned

**Approval evidence is valuable when anchored to exact requests/versions/policies and linked to actual access states.** No "Approved" button can replace JML, SoD, connectors, and reconciliation.

## 41. Approval Evidence Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Request has clear requester, beneficiary, role/scope | Snapshot/version created |
| Request missing tenant or target account mapping | NEEDS_INFO, no access granted |
| Reviewer lacks authority for role | DENY, record evidence |
| Reviewer has authority yet MFA/step-up unmet | Require policy-compliant assurance |
| User self-approves admin access | Blocked by SoD |
| Delegate outside resource scope | DENY |
| Delegation expired | Reject new decisions |
| Delegation granted broader than original authority | DENY |
| Request v1 approved, requester escalates role in v2 | Old approval superseded/re-reviewed |
| Role definition adds export permission post-approval | Impact analysis and re-evaluation |
| Policy v5 changes to v6 prior to execution | Current-policy check, blocks non-compliant grant |
| User becomes Leaver before grant task | SUPERSEDED, no grant |
| Mover user loses need for old role | Revoked per lifecycle, old approval does not retain access |
| Multiple valid assignments | Retain access only for justified scope |
| Non-responsive reviewer before deadline | Escalate/expire, never arbitrarily auto-approve |
| Reviewer selects REQUEST_INFO | Do not orchestrate grant |
| REJECTed yet automation still sends SCIM | Test FAILs, blocks target operation |
| Auto-approval rule omits version/inputs | Evidence completeness FAILs |
| Quorum requires 2 approvers yet only 1 APPROVEs | Not finalized as APPROVED |
| One approver REJECTs in ALL-required workflow | Do not execute |
| Two approvers decide concurrently | Transaction/state guard |
| Email "OK" unbound to request version | Insufficient evidence for sensitive access |
| Approve clicked with revoked session | DENY or investigate per policy |
| Admin spoofs `approver_id` in request body | Server derives identity from trusted auth context |
| Approval record holds raw token/client secret | Security FAIL |
| SCIM PATCH returns 200 yet target mismatched | Never mark VERIFIED |
| SaaS holds local role outside SCIM | Reconciliation detects it |
| Access review REVOKEs yet task fails | Decision kept, remediation remains open |
| Privileged JIT approval exceeds TTL | Block late activation; review/re-request |
| Break-glass lacks pre-approval per emergency policy | Record emergency authority + genuine post-review |
| Bot credential created by Leaver owner | Block credential issuance/stale action |
| NHA owner Mover while workload remains active | Handoff + credential risk review |
| Approval callback retried twice | Idempotent decision, no double grant |
| Target operation times out | Readback before retry |
| Outbox unpublished yet state committed | Durable event still dispatchable |
| Audit store unlawfully modified | Integrity verification detects per trust model |
| Signed approval event from compromised producer | Cross-check identity/authority and sources |
| Retention policy modified without approval | Governance alert/deny |
| Evidence export for auditor | Read rights, scope, manifest, and export audit |
| Approver email changes | Stable IDs maintain linkage |
| User holds same-named role in two tenants | Never grant wrong tenant |
| Backup recovery restores request v1 | Version/causation blocks replaying old grant |
| Negative authz test uses destructive transaction | Disallowed; use safe verification |
| Service app lacks readback API | UNVERIFIED with owner and compensating controls |
| Decision WITHDRAWN post-APPROVED pre-provision | Do not execute, preserve both events |
| Decision APPROVED then access revoked | Evidence chain shows both states |
| Retention expires while under legal hold | Preserved per policy |
| Approval UI shows cryptic role codes | UX/risk review requires improvement |
| Mass approval of thousands of items in seconds | Risk signal, without jumping to fraud conclusion |
| HRIS source event arrives late or out of order | Current source version, event effective time |
| Approval for tenant A used to provision tenant B | Scope binding blocks it |
| Old app access token remains post-revoke | Effective-access status partial/exception |

## 42. Common Mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Storing only `approved=true` | Unknown who/why/scope | Structured decision evidence |
| Merging requester/approver/executor | Loss of accountability | Stable IDs per principal |
| Skipping approver authority checks | Unauthorized approvals | Authority sources + policies |
| Allowing self-approval for sensitive access | SoD conflicts | Independent approval |
| Unbounded/unscoped delegation | Governance bypass | Versioned bounded delegation |
| Approving role names blind to permissions | Rubber-stamping | Effective permission summaries |
| Editing request post-approval | Approval misused on wrong target | Request snapshot/version binding |
| Reusing expired approvals | Unauthorized access grants | Expiry and execution rechecks |
| Retrying grants post-Leaver | Residual access | JML precedence + stale job guards |
| Treating HTTP 200 as granted/revoked | Target state mismatch | Reconciliation/readback |
| Not recording REJECT/WITHDRAW | Lost decision history | Append-only events |
| Not logging auto-approval rules | Unexplainable automated grants | Policy versions + input evidence |
| Using screenshots as sole evidence | Missing identity/time/scope | Audit trails + trusted contexts |
| Storing tokens/OTPs in audits | Credential exposure | Redaction and references |
| Treating signed events as policy-valid | Integrity differs from authorization | SoD/authority/current-policy checks |
| Retaining evidence indefinitely | Privacy/compliance risk | Retention policy + legal hold |
| Deleting bots upon owner Leaver | Disrupting valid workloads | Service owner handoffs |
| Skipping local SaaS roles | Residual access drift | Target effective access coverage |
| Closing recertification on reviewer click | Unexecuted REVOKEs | Verified remediation |
| Omitting policy/role versions | Unknown what approver consented to | Immutable snapshot versions |
| Skipping break-glass post-review | Ungoverned emergency privileges | Emergency audits and reviews |

## 43. Approval Evidence Design Checklist

Before taking IAM approval workflows to production:

- **Request:** Are request ID, version, subject, target, tenant, role, scope, expiry, and business reason present?
- **Identity:** Do requester/approver/beneficiary/executor have stable IDs?
- **Authority:** Did the approver hold authority for the resource/action/tenant at decision time?
- **AuthN:** Are SSO, MFA, or step-up aligned with risk level?
- **Delegation:** Are scope, effective window, expiry, and audits present?
- **SoD:** Are self-approval and multi-stage conflicts blocked?
- **Multi-stage:** Are ALL/ANY/quorum rules explicit, never mixing approvals across request versions?
- **Snapshot:** Are role/permission mappings, risk, policies, and input attributes versioned?
- **Lifecycle:** Can Joiner/Mover/Leaver make approvals stale?
- **Expiration:** Are approval and entitlement TTLs enforced accurately?
- **Automation:** Does auto-approval rely on approved rules with input/version evidence?
- **Privilege:** Do PAM/JIT/break-glass have session, TTL, and post-review evidence?
- **NHA:** Do service owners, credential issuance, trust, and decommissioning have governance?
- **Execution:** Do workers recheck current policy/JML before grants, with idempotency?
- **Targets:** Do SCIM/API/PAM/IdP have task/correlation IDs and readbacks?
- **Verification:** Are APPROVED/APPLIED/VERIFIED/UNVERIFIED separated?
- **Integrity:** Append-only/WORM/signatures as needed, independent audit store?
- **Security:** No raw tokens, private keys, passwords, or excessive HR data stored?
- **Privacy:** Clear retention, access/export controls, and legal hold?
- **Incident:** Are runbooks ready for forged approvals, leaked tokens, or altered policies?
- **Metrics:** Measuring authority, SoD, stale approvals, verified grants/revokes, and residual access?
- **Testing:** Tests covering negative paths, races, rollbacks, timeouts, and out-of-order JML events?

## 44. Key Principles to Remember

**Approval evidence is not merely a trace that someone clicked "Approve", but verifiable evidence of the full validity of the approval decision and its post-decision effects.**

Core principles:

1. **Bind requests and decisions precisely:** beneficiary, role/permission, target, tenant, scope, version, and expiry.
2. **Establish accountability:** requester, approver, authority, delegate, and executor are distinct principals.
3. **Protect decisions with policy:** check SoD, risk, authentication assurance, and approval authority.
4. **Snapshots are historical evidence:** preserve exact role/policy/request versions seen by approvers.
5. **Current-state checks guard execution:** old approvals must not grant access after Leaver or policy changes.
6. **Separate approval from authorization and target effect:** APPROVED differs from APPLIED, which differs from VERIFIED.
7. **Do not omit REJECT, EXPIRE, and WITHDRAW:** keep full event-based history.
8. **Auto-approval still requires evidence:** rule/version, inputs, decision, and policy owner.
9. **Special privileges require special controls:** data exports, PAM/JIT, break-glass, service credentials, and policy changes.
10. **Coordinate Joiner–Mover–Leaver:** grant on time, remove on role changes, terminate when relationships expire.
11. **Verify at target systems:** IdP/SSO, SCIM, SaaS local grants, PAM, and tokens/sessions may be separate access paths.
12. **Keep evidence trustworthy without exposing secrets:** append-only, integrity, access controls, data minimization, and retention.
13. **Auditing must support investigations:** from request/approval to connector/readback, correlation, and root cause.
14. **Do not hide open risks:** all unverified access needs UNVERIFIED/exception status and an owner.

**Conclusion:** an effective approval evidence program proves **the right authorized person decided the right access, for the right subject, for the right duration, under the right policy**, while connecting that decision to **actual access state**. Combining **IAM/IGA, IdP/SSO, SCIM, RBAC/ABAC/PBAC, PAM, Non-human identities, auditing, and Joiner–Mover–Leaver** reduces rubber-stamp approvals and, more importantly, reduces **residual access**.
