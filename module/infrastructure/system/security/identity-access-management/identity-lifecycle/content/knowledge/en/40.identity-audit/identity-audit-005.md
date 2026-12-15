# Access Review Evidence: Building Complete, Traceable, and Target-Verified Access Audit Evidence

**Access review evidence** is the collection of data, decisions, operational trails, and verification results proving that an **access review / access recertification** program inspected the right in-scope permissions, by authorized reviewers, at a defined point in time, and remediated invalid permissions per policy. Evidence serves **internal audits, incident investigations, risk governance, and proving control effectiveness**. It is not merely a dashboard screenshot saying "100% completed".

For example: a manager selects **REVOKE** for `finance.export@tenant-A` belonging to an employee who transferred departments. The IGA system stores the decision and dispatches a group removal command via SCIM. To prove the permission was revoked, you also need **results from the target application**, checks for remaining **direct grants/ACLs**, whether old tokens/sessions can still be used, and **when effective access was actually denied**. A line `decision=REVOKE` is evidence of a decision, **not itself evidence of completed revocation**.

This lesson belongs to the **Identity audit** chapter, topic **Access review evidence**, of module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. The module scope is **managing the identity lifecycle under Joiner–Mover–Leaver (JML)**, from verification, account creation, and access provisioning to review and revocation when roles change or individuals leave the organization. Evidence must link across **HR/VMS, IAM/IGA, IdP/SSO, SCIM, RBAC/ABAC, service accounts, PAM/PIM, target applications, and audit systems** to detect and reduce **residual access**.

**Core message:** **Review complete ≠ remediation complete ≠ effective access verified**. A trustworthy evidence package must prove **reviewed scope, decision rationale, decision-maker authority, executed changes, and effective access after changes**, while clearly stating any **unverified gaps**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define access review evidence, distinguishing **evidence artifacts, audit trails, review decisions, remediation tickets, readbacks, and control attestations**.
2. Build an **evidence chain from population → grant snapshot → reviewer → decision → remediation → target verification**.
3. Evaluate **completeness, accuracy, timeliness, integrity, traceability, proper authority, and reproducibility** of evidence.
4. Design evidence for **identity–account–role–entitlement–resource**, including inherited roles, direct ACLs, and grant sources outside IGA.
5. Distinguish **point-in-time (as-of) snapshots** from current permissions, post-snapshot events, and sync lags.
6. Verify **reviewer eligibility, delegation, independence, SoD**, and responsibilities of business/application/data owners.
7. Record **KEEP/REVOKE/MODIFY/ESCALATE/EXCEPTION** decisions with rationale, timestamps, policies, and evidence.
8. Know when **SCIM/connector success** is insufficient, and how to use **target readback/negative tests** to verify effective permissions.
9. Connect evidence to **Joiner–Mover–Leaver, privileged access, service/workload accounts, contractors, and federated identities**.
10. Build **evidence packages, audit queries, metrics, runbooks, tests, and checklists** without leaking sensitive information.

## 2. What Is and Is Not Access Review Evidence?

Review evidence consists of records usable to answer the audit question:

> "At the point in time under inspection, who had what access, why was that access in scope, who decided to keep or revoke it, based on what data, and does the system still allow use of non-compliant access?"

Artifacts typically include:

- **Population/scope record:** list of accounts, subjects, resources, and entitlements to review, plus selection criteria.
- **Source snapshot:** permissions snapshot taken from targets/IdP/directory and collection timestamps.
- **Ownership/reviewer mapping:** who has authority to review which permissions.
- **Decision record:** KEEP/REVOKE/MODIFY, actor, timestamp, rationale, and policy.
- **Approval/delegation:** decision authority, delegation, and SoD checks.
- **Remediation instruction:** permission change commands, request IDs, desired state.
- **Target acknowledgement:** connector/app responses on received or processed operations.
- **Readback/effective access verification:** assigned permissions and actual actions post-change.
- **Exception record:** risk, owner, compensating controls, deadline, and proper approvals.
- **Audit trail/integrity metadata:** source, version, timestamps, executing actors, and integrity.
- **Closure attestation:** verification conclusion backed by real evidence, not just a `completed` flag.

### 2.1. Items Insufficient on Their Own

| Single Artifact | What It Can Prove | What It Does Not Prove |
|---|---|---|
| Screenshot "Campaign 100% complete" | Dashboard reports processed per product logic | Complete population, valid decisions, and access revoked |
| Reviewer clicks KEEP | A decision action was stored | Decision-maker had proper authority and access is truly needed |
| Reviewer clicks REVOKE | Intent to revoke | Target removed grant, tokens/sessions lost access |
| Ticket "Resolved" | Ticketing workflow closed | Resource Server actually returns DENY |
| SCIM success response | Connector received/processed request per contract | All direct ACLs, local accounts, PATs, and sessions revoked |
| Log `user.active=false` in IdP | Account status in one system | Independent apps or unexpired JWTs are denied |
| CSV export of role list | A set of permissions was exported | Sufficient scope, accurate timing, and no out-of-catalog rights omitted |
| Signature/timestamp on report | Artifact has specific verification metadata | Source contents were accurate and complete |
| No audit events found | No events observed within queried log scope | No actual access occurred, especially given logging gaps |

**Audit principle:** Every conclusion must tie to **specific evidence and the limitations of that evidence**.

## 3. Access Review, Recertification, Remediation, and Identity Audit

**Access review** is the activity of evaluating existing access. **Access recertification** typically means re-confirming permissions via campaigns or risk triggers. **Remediation** executes needed changes. **Identity audit** evaluates and gathers evidence showing identity/access controls are properly designed and operating.

| Activity | Primary Question | Evidence Type |
|---|---|---|
| **Access inventory** | Who currently has what access? | Exports, entitlement graphs, assignment records |
| **Access review** | Is that access still fit for purpose? | Reviewer decisions, justifications, contextual data |
| **Recertification** | Was access recertified per cycle/event? | Campaign scope, completeness, certification records |
| **Remediation** | Were needed removals/edits executed? | Provisioning tasks, target responses, change records |
| **Verification** | Do actual target permissions comply? | Readbacks, permission checks, safe negative tests |
| **Audit** | Can scope, authority, process, and outcomes be proven? | Evidence packages + chain of custody |

Do not merge these six activities into a single `status=done` column. A good reporting system shows **items reviewed, items pending remediation, verified items, and open exceptions** separately.

## 4. Evidence Chain from Permissions to Outcomes

~~~mermaid
flowchart TD
    A["HR/VMS + IdP/Directory + Target APIs<br/>Identities, accounts, and entitlements"] --> B["Scope + population baseline<br/>SnapshotId + asOf + filters"]
    B --> C["Grant provenance + context<br/>RBAC, ABAC, ACL, role inheritance"]
    C --> D["Reviewer assignment<br/>Ownership + SoD + delegation"]
    D --> E["Decision record<br/>KEEP / REVOKE / MODIFY / ESCALATE"]
    E --> F{"Action requires changing<br/>effective access?"}
    F -->|No: valid KEEP| G["Check rationale and freshness<br/>Decision closure evidence"]
    F -->|Yes| H["Remediation task + desired state<br/>Owner, deadline, correlation"]
    H --> I["Connector / IdP / SCIM / Target<br/>Change role, account, ACL, key"]
    I --> J["Target readback + safe negative test<br/>Tokens/sessions/direct grants if needed"]
    J --> K{"Effective state<br/>satisfies policy?"}
    K -->|Yes| L["Verified closure<br/>Immutable audit references"]
    K -->|No / Unknown| M["Exception / escalation<br/>Owner + risk + next action"]
    M --> H
    G --> N["Audit evidence package<br/>Scope, decisions, gaps, integrity"]
    L --> N
    M --> N
~~~

**Note:** KEEP can also become stale if a **Mover, Leaver, role change, or incident** occurs post-review. Audits must preserve the decision's timestamp and validity window, never treating KEEP as perpetual approval.

### 4.1. Linkage Requires Stable IDs

A chain might use:

~~~text
campaignId=CAMP-Q4-2026
  -> populationSnapshotId=SNAP-2026-1201
  -> reviewItemId=RI-00921
  -> subjectId=P-2048
  -> targetAccountId=CRM-USER-8821
  -> entitlementId=customer.export@tenant-A
  -> grantSourceId=direct-acl-399
  -> reviewerAssignmentId=RA-731
  -> decisionId=DEC-1129
  -> remediationTaskId=REM-518
  -> targetChangeRequestId=CRM-REQ-991
  -> verificationId=VER-531
  -> auditPackageId=AUD-Q4-17
~~~

**Email, display name, and group label are not immutable identifier keys.** They can be renamed or reused; use stable canonical IDs and versioned mappings.

## 5. Attributes Determining Evidence Quality

| Attribute | Question to Answer | Example Check |
|---|---|---|
| **Completeness** | Covers all subjects, targets, and grants in scope? | Reconcile census against target account counts |
| **Accuracy** | Does data reflect actual permissions? | Compare source snapshot with target readback |
| **Timeliness** | Are data, decisions, and remediation on schedule? | `asOf`, `decisionAt`, `effectiveAt` |
| **Integrity** | Were artifacts altered or overwritten without control? | Append-only/controlled versions/hashes |
| **Authenticity** | Who or which system created the record? | Actor/workload ID, source signature/context |
| **Traceability** | Can conclusions trace back to grants and decisions? | Correlation IDs and versions |
| **Authority** | Did reviewer/approver have power to decide that item? | Role assignment/SoD/delegation evidence |
| **Reproducibility** | Can results be cross-checked against original inputs/policies? | Snapshots, query/filter versions |
| **Confidentiality** | Does evidence expose permission/secret data? | Least-privilege access, masking, encryption |
| **Availability** | When audit needs it, can artifacts be retrieved? | Retention, backups, retrieval tests |
| **Consistency** | Do systems record the same identity and time? | Clock skew, schema/correlation checks |
| **Objectivity** | Does evidence have independent sources when needed? | Target readback instead of only the operator's ticket |

**A signed, unaltered file can still be wrong** if generated from a list missing 30% of applications. **Container integrity does not guarantee source data completeness and accuracy.**

## 6. Population Evidence: Proving the Right Scope Was Reviewed

**Population** is the set of subjects/accounts/entitlements in scope for a campaign or control at a defined point in time. If population is incomplete, any "100% review complete" rate is misleading.

A scope definition must answer:

1. Which **applications/targets/resources** are reviewed?
2. Which subjects: **employees, contractors, guests, privileged personas, service accounts, workloads**?
3. Which permissions: roles, groups, **direct grants, nested roles, ACLs, API scopes, PIM eligibility, active sessions**?
4. Which specific **prod/staging** environments, tenants, and projects?
5. Effective permissions at what **as-of timestamp**?
6. From which sources and connector versions was data pulled?
7. How are accounts failing to match canonical identities handled?
8. By what criteria are items excluded, who approved, and with what evidence?
9. Were any systems unreachable or did connectors time out?
10. Were accounts/permissions created post-snapshot needing supplemental event-driven review?

### 6.1. Sample Scope Description

~~~yaml
# Sample evidence metadata, not a standard schema for a specific product.
campaignId: CAMP-Q4-2026
scopeVersion: 3
populationAsOf: "2026-12-01T00:00:00Z"
targetSystems:
  - crm-production
  - finance-reporting
subjectKinds: [EMPLOYEE, CONTRACTOR, WORKLOAD]
entitlementTypes: [ROLE, GROUP, DIRECT_ACL, API_SCOPE]
includePrivilegedGrants: true
includeOrphanAccounts: true
excludedScope:
  - target: legacy-archive
    reason: connector-not-ready
    owner: risk-owner
    exceptionRef: EXC-102
sourceSnapshots:
  - snapshotRef: CRM-SNAP-55
    collectedAt: "2026-12-01T00:10:00Z"
  - snapshotRef: FIN-SNAP-88
    collectedAt: "2026-12-01T00:12:00Z"
~~~

**This is a learning example.** Having approved exclusions does not turn unchecked scope into "completed"; reports must state **coverage gaps and remediation plans**.

### 6.2. Census and Reconciliation

An audit check might reconcile:

~~~text
Target active accounts discovered: 1,200
Linked to canonical identity:     1,130
Workload accounts with owner:         50
Unresolved/orphan accounts:           20

1,130 + 50 + 20 = 1,200

If the campaign has only 1,130 items:
  Cannot report 100% population reviewed.
  Must account for the remaining 70 accounts:
  Under which process were the 50 workloads reviewed?
  Who is responsible for investigating the 20 orphans?
~~~

This example uses simulated numbers. **One account holds multiple entitlements**, so review item count typically **differs from account count**; never apply a one-account-equals-one-permission formula unless real data matches it.

## 7. Point-in-Time Snapshots and Temporal Integrity

**Point-in-time snapshot** records permissions at `asOf`. It lets auditors know **which state the reviewer saw when deciding**.

Distinguish:

- `sourceEffectiveAt`: when the permission/engagement was deemed effective by the source system.
- `observedAt`: when the collector/connector observed the data.
- `snapshotCreatedAt`: when the aggregated dataset was locked.
- `reviewAssignedAt`: when the item was assigned to the reviewer.
- `decisionAt`: when the decision was recorded.
- `remediationRequestedAt` and `appliedAt`.
- `verificationObservedAt`: when the target was re-checked.

~~~text
12/01 10:00   Snapshot: role=finance.export
12/01 14:00   IAM receives Mover event, role must be removed
12/02 09:00   Reviewer views 12/01 snapshot
12/02 09:05   Reviewer clicks KEEP based on old data
12/02 09:10   Mover policy decides REVOKE

Mandatory evidence:
  Prove KEEP decision relied on old snapshot,
  and why current Mover/authorization policy
  must override that stale conclusion.
~~~

### 7.1. Never Edit Old Snapshots to "Match Current State"

If permissions change post-snapshot, store a **change event or new snapshot version**, rather than directly editing historical records. Altering snapshots destroys reproducibility regarding what data the reviewer saw.

### 7.2. Eventual Consistency Does Not Mean Immediate Loss of Access

A target updates a role at 10:00; directory replicas or token caches may converge later. Evidence should store **change times, observation timestamps, read sources, and confidence levels**, rather than labeling all timestamps "revoked".

## 8. Identity–Account–Entitlement Lineage

In IAM, one person or workload may own multiple accounts and multiple permission assignment paths:

~~~text
Canonical subject: P-2048
  ├─ IdP account: idp-P-2048
  │    └─ Group: Sales-Editors
  │         └─ Application role: crm.editor@tenant-A
  ├─ CRM local account: crm-P-2048
  │    └─ Direct ACL: customer.export@tenant-A
  └─ Cloud account: cloud-P-2048
       └─ Eligible PIM: project.owner@project-Z
~~~

**Reviewing group memberships alone can miss direct ACLs**, and **reviewing active PIM grants can miss eligible permissions activatable in the future**.

### 8.1. Minimum Lineage Columns

| Data | Question |
|---|---|
| **Canonical subject** | Who is the authoritative source subject? |
| **Target account** | Which account in the application holds access? |
| **Entitlement** | Which action, resource, tenant, environment? |
| **Grant source** | Role, group, policy, direct ACL, delegation, or exception? |
| **Grant chain** | Through which inherited groups/roles? |
| **Grant owner** | Who is accountable for the resource/permission? |
| **Effective time** | From when to when is access valid? |
| **Credential/session exposure** | Are there associated tokens/PATs/keys/sessions? |
| **Review status** | Who decided on which permission? |
| **Current access** | Which actions does the API/target currently accept? |

### 8.2. Avoid Decisions Based Solely on Group Names

The name `APP-GRP-17` does not tell reviewers whether the group grants **data reading or production administration**. Evidence needs a versioned **entitlement dictionary** or role→permission/resource mapping so reviewers can make informed decisions.

## 9. Assigned Access and Effective Access Are Two Different Evidences

- **Assigned access:** roles/entitlements configured as granted.
- **Effective access:** actions the target/Resource Server actually permits after evaluating roles, ACLs, deny policies, attributes, tokens/sessions, and context.

Example:

~~~text
IGA:
  desired entitlement = NONE

Directory:
  group Sales-Editors removed

CRM:
  direct ACL customer.export = ALLOW

Resource Server:
  current token + direct ACL => PERMIT

Conclusion:
  IGA desired state is right, yet access is not revoked.
~~~

**Do not guess effective access merely by summing role names.** RBAC, ABAC/PBAC, deny policies, tenant constraints, and request contexts can make effective permissions differ from permissions "on paper".

### 9.1. Three Data Layers to Preserve

1. **Desired:** permissions under current JML/access policies.
2. **Observed assigned:** roles/groups/ACLs from target systems.
3. **Verified effective:** permission outcomes at the PEP/Resource Server within tested scope.

If effective access cannot be checked, record **UNKNOWN/PENDING_VERIFICATION**, never flip it to PASS.

## 10. Selecting Reviewers and Proving Authority

Appropriate reviewers depend on the access:

- **Line manager:** knows whether the employee still needs access for duties.
- **Application owner:** understands semantics of app roles/entitlements.
- **Data owner:** evaluates access to sensitive data.
- **Privileged access owner:** reviews cloud admins, directory admins, PIM/PAM.
- **Business sponsor:** confirms contractor/guest/partner engagements.
- **Technical/service owner:** reviews service accounts/workload identities.
- **Independent risk/security approver:** evaluates exceptions/SoD when policy requires.

### 10.1. Evidence of Reviewer Assignment

Store:

- Stable `reviewerId` and `reviewerKind/role`.
- Source determining the reviewer: manager hierarchy, resource ownership, service catalog.
- `assignmentAt` and authority snapshot.
- Permitted review scope: app, resource, tenant, risk tier.
- Reviewer's own **JML/active status** at decision time.
- Delegation: who delegated, to whom, when, expiry, and scope.
- SoD/independence checks and outcomes.
- Reassignment history and reasons.

### 10.2. Seniority Does Not Automatically Confer Universal Authority

CEO, IAM admin, or a reviewer's manager does not necessarily hold authority to certify **all production data and roles**. Escalation/delegation must check **resource ownership, policy approval matrices, and conflicts of interest**, not just job rank.

## 11. Separation of Duties and Self-Certification

**Separation of Duties (SoD)** prevents the same person from arbitrarily **requesting access, self-granting, self-certifying, and self-verifying revocation**.

Example:

~~~text
Person P-51:
  Requester of production.admin
  Granter of role production.admin
  Reviewer confirming KEEP of P-51's own access
  Editor of logs proving access is valid

Audit:
  Records exist yet independence is very weak.
~~~

### 11.1. What Does SoD Evidence Include?

- Matrix of role/requester/approver/reviewer/remediator.
- Policy version and exception conditions.
- Conflict check results at review time.
- If delegated, valid delegation evidence.
- If exceptioned, clear risk owner and expiry.
- Independent verification trails from targets or other teams.

**It is not always necessary for four separate individuals to exist**; SoD rigor should match policy, access sensitivity, and operational capacity. However, if policy mandates independent review, a self-certification checkbox **does not replace independent controls**.

## 12. Decision Evidence: Recording Both Outcomes and Reasons

A complete decision record typically requires:

| Field | Content |
|---|---|
| `reviewItemId` | Item linked to snapshot and grant |
| `decisionId` | Immutable ID of the decision action |
| `decisionType` | KEEP, REVOKE, MODIFY, ESCALATE, EXCEPTION |
| `decisionActorId` | Executing reviewer/delegate |
| `decisionAt` | Trustworthy timestamp |
| `decisionReason` | Business need or risk, not just "OK" |
| `referenceEvidence` | Ticket, engagement, service catalog, policy |
| `entitlementScope` | Resource, action, tenant, environment |
| `sourceVersion` | Data used by the reviewer |
| `authorityCheckRef` | Basis allowing the reviewer to decide |
| `policyVersion` | Applied rule set |
| `decisionOutcome` | Which changes must be deployed |

### 12.1. Decisions Have Distinct Meanings

| Decision | Mandatory Evidence Content | Next Step |
|---|---|---|
| **KEEP** | Current need, right owner/scope, valid reviewer | Record; continue monitoring JML and expiry |
| **REVOKE** | Why no longer needed/eligible | Remove entitlement/credential and verify |
| **MODIFY** | Before/after scope, reason, and approval | Apply new scope, verify positive/negative |
| **ESCALATE** | Cannot decide yet, routed to whom and why | New owner, deadline, and triage |
| **EXCEPTION** | Risk, approval, TTL, compensating controls, and remediation plan | Track expiry, do not call verified fixed |
| **NEEDS_INFORMATION** | Missing data, source, fixing owner, deadline | Supplement evidence before deciding |

**Blank decisions or missing responses are not KEEP.** If policy applies auto-close or overdue rules, explicitly record the **policy engine action** instead of fabricating a reviewer decision.

### 12.2. Decision Reasons Must Be Verifiable

`Keep because manager approved` is a weak rationale if the reviewer does not know what permissions the entitlement grants. Better is stating **required duties, resource scope, active engagement, time limits, and relevant policy**, without recording unnecessary personal data.

## 13. Sample Review Decision JSON (Illustrative)

~~~json
{
  "campaignId": "CAMP-Q4-2026",
  "populationSnapshotId": "SNAP-2026-1201",
  "reviewItemId": "RI-00921",
  "subject": {
    "canonicalId": "P-2048",
    "kind": "EMPLOYEE",
    "engagementRef": "ENG-288"
  },
  "target": {
    "applicationId": "crm-production",
    "accountRef": "CRM-USER-8821",
    "tenantId": "tenant-A"
  },
  "entitlement": {
    "action": "customer.export",
    "resourceScope": "tenant-A",
    "grantSourceRef": "direct-acl-399",
    "riskTier": "HIGH"
  },
  "reviewer": {
    "actorRef": "DATA-OWNER-12",
    "authorityCheckRef": "AUTHZ-REV-665",
    "delegationRef": null
  },
  "decision": {
    "type": "REVOKE",
    "decidedAt": "2026-12-08T09:30:00+07:00",
    "reasonCode": "NO_LONGER_REQUIRED_AFTER_MOVER",
    "justificationRef": "MOVER-ENG-288",
    "policyVersion": "review-policy-v3"
  },
  "remediation": {
    "taskRef": "REM-518",
    "status": "PENDING_TARGET_VERIFICATION"
  },
  "evidenceRefs": [
    "TARGET-SNAPSHOT-882",
    "OWNERSHIP-CATALOG-42"
  ]
}
~~~

**This is a learning structure**, not a real user record or mandatory schema. Do not insert passwords, access/refresh tokens, private keys, or copies of customer data into evidence JSON.

### 13.1. Reviewer Actions Must Be Events

If a reviewer changes a decision from KEEP to REVOKE after discovering a Mover, store **two timestamped events with reasons and a supersession link**. Never overwrite the old record to make it appear only the right decision occurred initially.

## 14. Remediation Evidence: From Decision to Change Command

For REVOKE/MODIFY, evidence must clearly show:

1. **Desired state:** which permissions must vanish or shrink in scope.
2. **Source grant:** which role/group/ACL currently grants the permission.
3. **Remediation owner:** team or automation permitted to modify the target.
4. **Change ID:** ticket, workflow, connector request/correlation.
5. **RequestedAt/attemptedAt:** when the command was sent.
6. **Target response:** success, error, timeout, retry, partial success.
7. **AppliedAt:** target confirmed update per API semantics.
8. **ReadbackAt:** timestamp verifying permissions changed.
9. **Residual access:** whether tokens, sessions, direct ACLs, or credentials persist.
10. **Exceptions:** if unmet, who bears risk and next deadline.

### 14.1. Do Not Confuse "Command Sent" with "Applied"

~~~text
Decision: REVOKE role=finance.admin
  -> IGA creates task
  -> Connector sends PATCH /Groups
  -> HTTP 202 Accepted
  -> Queue receives job, target not guaranteed to have applied
  -> Target updates group
  -> Old access tokens / direct roles may remain
  -> Actual permission check -> DENY or PERMIT?
~~~

**HTTP 202/200** must be interpreted per the **specific endpoint contract**. No generic status code guarantees all effective access across related systems is gone.

## 15. Target Readback: Evidence of Actual Access

**Readback** queries or observes post-change state from the target system, not merely re-reading IGA records. It should inspect relevant grant sources:

- Role assignments at application/cloud.
- Group memberships and nested group/role inheritance.
- Direct ACLs, local permissions, share links if in scope.
- PAM/PIM eligibility and active grants.
- Service accounts, API keys/PATs, certificates, and secret access.
- Sessions/tokens still accepted by the Resource Server.
- Influencing ABAC/PBAC policies and attributes.
- Actual resource/tenant/environment, not just role names.

### 15.1. Four Readback Statuses to Distinguish

| Status | Meaning |
|---|---|
| **VERIFIED_DENIED** | Action to be revoked was denied by target within tested scope |
| **VERIFIED_ALLOWED** | Action remains permitted per reliable test/query |
| **UNKNOWN** | Inconclusive due to missing data, inspection permissions, or target error |
| **NOT_APPLICABLE** | No corresponding check per approved scope; requires reason |

**UNKNOWN must never be flipped to VERIFIED_DENIED.** And a DENY test on **one endpoint** does not prove **all other APIs/tenants/credentials** are blocked.

### 15.2. Negative Tests Must Be Safe

Never delete data or export production data just to test permissions. Use:

- Target's trusted authorization-check endpoints.
- Appropriate read-only APIs designed for permission checks.
- Safe DENY tests in appropriate test environments.
- Permission graphs/readbacks from policy engines with up-to-date data.
- Session/token status checks if supported by the system.

Record **expected outcome, observed outcome, scope, timestamp, account/credential context, and test method**. Clearly state test limitations.

## 16. Access Review Evidence in the Joiner Lifecycle

When someone is a **Joiner**, HR/VMS provides the source identifying identity, engagement, initial roles, and effective dates. If reviews discover improper initial access, evidence must link:

- `identityProofingRef` or onboarding approval, without copying ID documents.
- Canonical subject and engagement `effectiveAt`.
- Birthright role/permission catalog version.
- Requests/approvals for additional access, resource owners.
- Account/role provisioning tasks and target readbacks.
- Review decisions if triggered by events/risk.
- Tokens/sessions issued before the start date, if any.
- SoD/least privilege for initial privileged accounts.

**An already-created account does not prove it is allowed to access production before `effectiveAt`.** Evidence must tie **valid start dates** to provisioning policies and actual authorization.

## 17. Evidence for Mover: Did Old Permissions Actually Disappear?

**Mover** changes responsibilities, department, project, or location. The account may remain ACTIVE, yet **part of its permissions must be removed**.

~~~mermaid
sequenceDiagram
    autonumber
    participant H as HR / VMS
    participant I as IAM / IGA
    participant R as Reviewer / Resource owner
    participant T as Target App / SCIM / API
    participant V as Verification / Audit

    H->>I: Mover event + effectiveAt
    I->>I: Compare old/new desired entitlements
    I->>R: Review affected old/new rights
    R-->>I: REVOKE export@tenant-A
    I->>T: Remove old group / direct ACL
    T-->>I: Connector outcome
    V->>T: Readback group, ACL, token effect
    T-->>V: Access denied/allowed/unknown
    V-->>I: Verified evidence or escalation
~~~

### 17.1. Required Evidence

1. Mover event from a trusted source and effective timestamp.
2. Before/after roles/engagements and current business scope.
3. Old permissions found across **IdP groups, local ACLs, direct grants, and privileged eligibility**.
4. Authorized reviewer confirming keep/revoke/modify.
5. Remediation, target change ID, and outcome.
6. Safe negative tests for old actions and appropriate positive checks for new access.
7. If **two engagements** exist, prove only baseless permissions were revoked without breaking other valid access.

**Do not wait for sessions to hit idle timeout** and call Mover handled if policy requires denying old actions sooner.

## 18. Evidence for Leaver: Prioritizing Access Cutoff Milestones

**Leaver** requires strict evidence of the **ineligibility milestone** and residual access paths.

Example:

~~~text
HR/VMS effectiveAt: 2026-12-15 17:00 +07
IdP disableAt:      2026-12-15 17:00 +07
SCIM target update: 2026-12-15 17:02 +07
API JWT expiresAt:  2026-12-15 17:45 +07
Verified API deny:  2026-12-15 17:06 +07

Audit conclusion:
  Target API blocked at 17:06 within tested scope;
  cannot record "revoked exactly at 17:00"
  if policy requires immediate cutoff at effectiveAt.
~~~

### 18.1. Targets to Sweep

- IdP accounts/sessions, SSO connections.
- Local application accounts not using SSO.
- Directory groups and SCIM-provisioned assignments.
- Access tokens/refresh tokens, PATs/API keys, SSH certificates/keys.
- PAM/PIM eligible roles, active privileged sessions.
- Cloud IAM, database ACLs, shared resource permissions.
- External guest/contractor engagements and sponsors.
- Service credentials previously known or manageable by the Leaver.
- Access derived from **multiple unterminated engagements**.

### 18.2. Do Not Legitimize Residual Access via Campaign Deadlines

A reviewer may have three days left in a quarterly campaign, yet Leaver policy requires cutting access at `effectiveAt`. **Evidence must never use "campaign not due yet" to justify baseless residual access.**

### 18.3. Leaver Completion Needs Clear Scope

Avoid saying "100% revoked" if local apps, cloud tokens, or privileged sessions were not covered. Conclusions need **verified systems, unchecked paths, remediation owners, and deadlines**.

## 19. Privileged Access Evidence and Special Access Paths

**Privileged access** can include cloud admins, directory admins, database admins, CI/CD secret authorities, PAM-managed accounts, PIM eligible roles, and emergency access.

| Privilege Type | Required Evidence |
|---|---|
| **Standing admin** | Role assignment, purpose, owner, independent reviewer, expiry if any |
| **PIM eligible** | Current eligibility, activation conditions, review decision |
| **PIM active/JIT** | Activation start/end, approval, action logs, target role/session status |
| **PAM shared account** | Actor–checkout–session mapping, monitoring, and post-review |
| **Break-glass** | Incident/ref, reason, actor verification, monitoring, credential cleanup |
| **Admin API key/PAT** | Principal, scope, issuance/rotation/revoke, and target denial |
| **Cloud root/emergency account** | Credential governance, restricted custodians, activity checks, post-review |

### 19.1. "Unused Role" Does Not Mean "No Access"

Someone may not have activated a PIM eligible role for months yet still **possesses the ability to activate**. Review evidence must check **eligible assignments**, not only active sessions or last-used logs.

### 19.2. Special Privileges Have Multiple TTL Layers

JIT activation expired yet a database session retains privileges? Evidence must link **activation expiry → target role/session enforcement → effective access**, not rely solely on the PIM timer.

## 20. Evidence for Service Accounts and Non-Human Identities

A **non-human account (NHA)** has no line manager like human employees. The appropriate reviewer is typically the **technical/service owner**, alongside data/resource owners when the NHA accesses sensitive data.

Minimum evidence:

- Canonical workload/service ID, target account/service principal ID.
- Owner team, backup owner, business purpose, and dependencies.
- Environment, tenant, resource/action scope.
- Authentication method: managed identity, workload federation, certificate, client secret, etc.
- Credential/key/token references and rotation/expiry status; **no plaintext secrets**.
- Deployment/job ID proving the workload remains validly in use.
- Privileged roles, SoD, and external API scopes.
- Review decision + approval and business necessity rationale.
- Remediation/deprovision steps upon workload retirement.
- Target readback; old permissions gone and automation does not auto-regrant.
- If owner is Mover/Leaver, evidence of **ownership transfer** and human secret access cleanup.

### 20.1. Ownerless Service Account Is Not Automatically Unused

A workload `svc-monthly-recovery` may run rarely yet be essential for recovery. Conversely, a daily-running `svc-sync` may improperly retain `cloud.admin`. Evidence must rely on **purpose + risk + dependency + scope**, not just `lastLogin`.

### 20.2. Owner Leaver Differs from Workload Retirement

The departure of the person who created a service principal does not mean immediately deleting a principal serving production. **Remove the person's management permissions, transfer ownership, evaluate credentials known to them, and manage the workload under its own lifecycle**, with audits and readbacks.

## 21. Contractors, Guests, and Partner Federated Identities

**Contractors/guests/federated identities** typically have authentication sources and contract relations distinct from employees. Evidence must clarify **issuer, external subject, canonical mapping, sponsor, engagement, and target scope**, avoiding inferring from "successful SSO login" that work access remains valid.

| Question | Possible Required Evidence |
|---|---|
| Who is the real subject? | Issuer + stable subject ID, guest ID, and target account mapping |
| Why do they have access? | Engagement/sponsor and approved access requests |
| When does access expire? | Effective start/end, time-bound exception if any |
| Where can they access? | Application, tenant, project, resource/action |
| Who reviews? | Business sponsor, application/data owner, authority evidence |
| Was it revoked? | Local grants, SSO/sessions/tokens, and target readback |

### 21.1. One Person Holding Multiple Engagements

If a contractor finishes project A while holding an active contract on B, evidence must **prove A permissions were revoked at effective cutoff** without wrongly deleting valid B permissions. Do not just look at `user.active=true` or `false` in one IdP and treat all permissions as explained.

### 21.2. Federation Does Not Replace Local Authorization

A partner IdP may authenticate guests, yet the application must check **sponsor/engagement and resource policies**. When a partner stops provisioning users or trust changes, audits must record **local permissions and issued tokens/sessions**, not only the SSO source.

## 22. Evidence Limits Across IdP, Directory, SCIM, and Targets

| Component | Evidence Provided | Does Not Automatically Prove |
|---|---|---|
| **HR/VMS** | JML events, engagements, managers, effectiveAt | App revoked local accounts |
| **IAM/IGA** | Scope, review items, decisions, desired state | All targets applied access changes |
| **IdP/SSO** | Account status, auth, SSO sessions, groups | All local ACLs and bearer tokens revoked |
| **Directory/AD/LDAP** | Memberships, accounts, nested groups, replication | Permissions granted directly in apps outside directory |
| **SCIM** | Users/Groups updates, requests/responses | PATs, API keys, direct grants, and target sessions |
| **Authorization Server** | OAuth grants/token issuance/revocation | Issued JWTs immediately rejected by Resource Server |
| **PAM/PIM** | Eligible/active privileged roles, checkouts/sessions | Target session terminated |
| **Resource Server/PEP** | PERMIT/DENY for specific action/resource/context | All unchecked access paths are safe |
| **SIEM/audit store** | Events with timeline/correlation | No actions occurred during log loss windows |

### 22.1. Example Chain with Discrepancies

~~~text
HR: 17:00 Leaver effectiveAt
IdP: 17:00 Account disabled
IGA: 17:01 Desired state REVOKE
SCIM: 17:02 Request acknowledged
Target API: 17:05 customer.export still PERMITs

Conclusion:
  Orchestration workflow ran,
  yet there is no evidence of completed revocation
  because effective access still violates policy.
~~~

**Do not set `remediationComplete=true` solely from connector responses**, unless the specific contract and scoped checks actually guarantee it.

### 22.2. Time Clocks

Record `requestedAt`, `acknowledgedAt`, `appliedAt`, `observedAt`, `verifiedAt`, instead of sharing one timestamp across all steps. Clock skew/queue delays/replication can distort timelines if time sources are unclear.

## 23. Evidence for RBAC, ABAC, and PBAC

**RBAC** assigns permissions via roles; **ABAC** uses subject/resource/action/context attributes; **PBAC** applies general policies. Evidence cannot be just a group/role list.

Example policy logic:

~~~text
PERMIT invoice.export if:
  subject.kind = EMPLOYEE
  AND subject.department = FINANCE
  AND subject.status = ACTIVE
  AND resource.tenant = subject.allowedTenant
  AND action = invoice.export
  AND no explicit deny

If Mover changes department:
  Need authoritative source event, policy version,
  attribute freshness, PEP decision, and target readback.
~~~

An account removed from group `FinanceReaders` yet still holding direct grant `invoice.export` can continue using the permission.

### 23.1. Client Self-Asserted Data Is Not Evidence

`department=FINANCE` in a client-sent request body is untrustworthy. Attribute evidence must come from **trusted sources or verified identity claims**, along with freshness and trust boundaries.

### 23.2. Policies Change Over Time

Preserve the policy/attribute snapshot the reviewer used, while **evaluating current policies** during remediation/verification. Never rewrite historical records as if new policies existed earlier.

### 23.3. Tokens Can Retain Old Claims

An already-issued JWT can hold old roles even after IAM updates roles. Audits must inspect whether the **Resource Server blocks by policy-required time**, rather than inferring from token `exp` or group snapshots.

## 24. Exceptions, Overdue Items, and Unverified Statuses

A decision that cannot be immediately remediated requires an accountable **exception**, never fake closure.

| Field | Example or Purpose |
|---|---|
| `exceptionId` | EXC-2026-21 |
| `linkedReviewItemId` | Affected item and grant |
| `reasonCode` | Migration dependency, target outage, etc. |
| `riskTier` | Risk level of remaining access |
| `riskOwner` | Authorized exception approver per policy |
| `actionOwner` | Team executing remediation |
| `compensatingControls` | Gateway/network restrictions, alerts, monitoring |
| `expiryAt` | When exception must be remediated/re-reviewed |
| `originalDueAt` | Original deadline, never overwritten |
| `extendedDueAt` | Authorized adjusted deadline |
| `verificationRequirement` | Conditions to close |
| `escalationRef` | Escalation link when overdue |

### 24.1. Three Types of Overdue

1. **Decision overdue:** authorized reviewer has not provided a valid decision.
2. **Remediation overdue:** REVOKE/MODIFY decision exists yet target has not reached desired state.
3. **Verification overdue:** operation reported complete yet lacks scoped readback.

**Emailing a reviewer does not fix a broken SCIM connector.** When remediation is overdue, assign target/connector owners alongside risk escalation.

### 24.2. Approved Exception ≠ Verified Closure

An exception temporarily accepting risk **does not prove access was revoked**. Dashboards should display `EXCEPTION_OPEN`, risk owner, expiry, and next action separately.

### 24.3. Deadline Extensions Do Not Erase History

Retain `originalDueAt`, `extendedDueAt`, reason, approver, and extension count. Do not shift history to make "on-time" metrics look prettier.

## 25. Evidence Integrity and Chain of Custody

Evidence holds value when it can prove **source, time, change history, and who accessed it**. Mechanisms:

- **Append-only event history:** never edit old decisions; write amendment/superseding events.
- **Controlled versioning:** snapshots, policies, entitlement dictionaries, queries, and reports are versioned.
- **Hashes/digests:** detect files altered relative to reference baselines.
- **Signatures when appropriate:** help prove artifacts came from trusted sources and remain unaltered per key model.
- **Separated privileges:** reviewers or target admins cannot arbitrarily delete their own evidence.
- **Time synchronization:** timestamps from trusted sources, measuring clock skew.
- **Storage controls:** encryption, backups, retrieval tests, retention, and legal hold where applicable.
- **Audit of evidence access:** who viewed, exported, shared, redacted, or deleted.
- **Independent source checks:** compare IGA events against target audits and Resource Servers.
- **Completeness proof:** reconcile full populations and log gaps.

### 25.1. Hashes Do Not Prove Content Accuracy

A CSV missing 200 direct grants can still have a valid SHA-256. Hashing supports **post-collection integrity preservation**; **coverage, data quality, source trust, and freshness** are needed separately.

### 25.2. "Immutable" Has Practical Limits

Object storage with retention mode may have differing administrative permissions or deletion paths per configuration. Never call evidence "tamper-proof" absolutely without checking the threat model and protective controls.

### 25.3. Reference Custody Metadata

~~~text
artifactId: EVID-288
sourceSystem: crm-audit-api
sourceAsOf: 2026-12-10T09:18:00Z
collectedAt: 2026-12-10T09:20:00Z
collectorIdentityRef: audit-collector-prod
queryRef/version: QRY-52/v4
hashAlgorithm: SHA-256
digestRef: HASH-208
transformationRef: MASK-2
custodianRef: audit-store-prod
retentionPolicyRef: RET-ACCESS-3
accessAuditRefs: [READ-721, EXPORT-81]
~~~

**Do not attach raw secrets or raw personal data to prove provenance.** References must be retrievable via controlled repositories.

## 26. Privacy and Access Control for Evidence

A review report can expose **who holds admin rights**, production applications, customer data, HR status, and unfixed weaknesses. Therefore:

1. **Least privilege:** reviewers see only their assigned items/resources.
2. **Need-to-know:** audit, risk, and security receive only approved scope.
3. **Minimization:** use stable references instead of full personal profiles.
4. **No secrets:** never log passwords, access/refresh tokens, raw session IDs, private keys, OTPs.
5. **Encryption:** protect at rest/in transit with proper key management.
6. **Retention:** per specific policies and legal obligations; avoid arbitrary universal periods.
7. **Controlled exports:** log who downloads or shares reports, keeping originals upon redaction.
8. **Reassignment:** revoke item viewing permissions from former reviewers when duties end.
9. **Audit independence:** target editors cannot control all their own audit logs.
10. **Discovery:** do not allow every employee to query the full entitlement graph just because it is "audit data".

### 26.1. Difference Between Redaction and Altering Evidence

Redaction for shared versions is a **logged transformation**. Never overwrite protected repository originals without leaving provenance.

## 27. Sample Access Verification Result JSON

~~~json
{
  "verificationId": "VER-531",
  "reviewItemId": "RI-00921",
  "remediationTaskRef": "REM-518",
  "verifiedAt": "2026-12-08T10:25:00+07:00",
  "verifierRef": "IAM-VERIFY-SVC",
  "verificationPolicyVersion": "VERIFY-POL-v2",
  "subjectRef": "P-2048",
  "target": {
    "applicationId": "crm-production",
    "accountRef": "CRM-USER-8821",
    "tenantId": "tenant-A"
  },
  "desiredState": {
    "action": "customer.export",
    "shouldPermit": false
  },
  "checks": [
    {
      "kind": "TARGET_DIRECT_ACL_READBACK",
      "observedAt": "2026-12-08T10:24:52+07:00",
      "result": "GRANT_ABSENT",
      "sourceRef": "CRM-AUDIT-REF-711"
    },
    {
      "kind": "SAFE_AUTHORIZATION_CHECK",
      "observedAt": "2026-12-08T10:25:00+07:00",
      "result": "DENY",
      "sourceRef": "AUTHZ-CHECK-55"
    }
  ],
  "status": "VERIFIED_DENIED",
  "limitations": [
    "Independent long-lived tokens require a separate check"
  ],
  "evidenceDigestRef": "HASH-REF-208",
  "correlationId": "IAM-CORR-889"
}
~~~

Data is purely illustrative. **VERIFIED_DENIED applies only to the checked action/resource/tenant/context**; do not infer other unchecked access paths are blocked.

## 28. Sample Evidence Package Manifest

~~~yaml
# Learning example, not a standard product schema.
packageId: AUDIT-ACCESS-2026-Q4-17
controlId: ACCESS-RECERTIFICATION
campaignId: CAMP-Q4-2026
createdAt: "2026-12-20T08:00:00Z"
asOf: "2026-12-01T00:00:00Z"
scopeVersion: 3
population:
  snapshotRefs: [CRM-SNAP-55, FIN-SNAP-88]
  includedItemCount: 1290
  unresolvedAccounts: 20
  exclusions:
    - exceptionRef: EXC-102
review:
  decisionEventRefs: [DECISION-BATCH-11]
  reviewerAuthoritySnapshotRef: REVIEWER-SNAP-15
  sodCheckRef: SOD-CHECK-8
remediation:
  taskRefs: [REMEDIATION-BATCH-20]
  verificationBatchRefs: [VERIFY-BATCH-24]
exceptions:
  openRefs: [EXC-102, EXC-118]
integrity:
  manifestVersion: 1
  digestRef: HASH-REF-208
  provenanceRef: COLLECTOR-TRACE-90
retention:
  policyRef: RET-ACCESS-3
  protectedStoreRef: AUDIT-STORE-3
closure:
  result: PARTIALLY_VERIFIED
  unresolvedRiskOwnerRef: IAM-RISK-OWNER
~~~

Numbers and IDs are simulated. **PARTIALLY_VERIFIED** is helpful when transparently surfacing coverage gaps; far better than reporting "100% PASS" while ownerless accounts or unread items remain.

## 29. Illustrative SQL Reconciling Decisions and Verification

Suppose the analytics system has tables:

~~~text
review_item(item_id, campaign_id, snapshot_id,
            subject_id, target_id, entitlement_id, due_at)
decision(item_id, decision_type, reviewer_id,
         decided_at, authority_valid)
remediation(item_id, task_id, status, requested_at)
verification(item_id, status, observed_at)
~~~

Illustrative query finding **REVOKE/MODIFY items lacking satisfactory verification**:

~~~sql
-- Illustrative SQL; adjust schema, event versions,
-- policies, and query permissions prior to production use.
SELECT
    r.campaign_id,
    r.item_id,
    r.subject_id,
    r.target_id,
    r.entitlement_id,
    d.decision_type,
    m.status AS remediation_status,
    v.status AS verification_status
FROM review_item AS r
JOIN decision AS d
  ON d.item_id = r.item_id
LEFT JOIN remediation AS m
  ON m.item_id = r.item_id
LEFT JOIN verification AS v
  ON v.item_id = r.item_id
WHERE r.campaign_id = 'CAMP-Q4-2026'
  AND d.decision_type IN ('REVOKE', 'MODIFY')
  AND (
      v.item_id IS NULL
      OR v.status NOT IN ('VERIFIED_DENIED', 'VERIFIED_DESIRED_SCOPE')
  );
~~~

**Crucial limitation:** If an item has multiple decisions or verifications over time, a naive join can create duplicates or use outdated results. Real audit systems must resolve the **current effective decision, supersession, latest appropriately scoped verification, snapshots/versions, and target states**.

### 29.1. Population Reconciliation

~~~text
Entitlement edges discovered at targets as of asOf
  MINUS
Entitlement edges with review items in campaign as of same asOf
  =
Candidate coverage gaps

Each gap must be classified:
  Connector freshness?
  Approved exclusion?
  Out-of-catalog direct grant?
  Non-human/orphan account?
  Wrong identity correlation?
~~~

**Do not delete gaps from the denominator** merely because they cannot be explained immediately.

## 30. Pseudocode Evaluating Evidence for a Review Item

This Python snippet illustrates logic only and does not replace a real audit system:

~~~python
def classify_evidence(item, sources):
    # sources must be trustworthy and supply source versions/timestamps.
    population = sources.population_snapshot(item.snapshot_id)
    if population is None or not population.contains(item.item_id):
        return "POPULATION_EVIDENCE_MISSING"

    decision = sources.current_effective_decision(item.item_id)
    if decision is None:
        return "DECISION_MISSING"

    authority = sources.reviewer_authority(decision.reviewer_id,
                                            decision.decided_at)
    if not authority or not authority.valid_for(item):
        return "DECISION_AUTHORITY_UNVERIFIED"

    if not sources.is_consistent_with_current_jml(item, decision):
        return "STALE_OR_INVALID_DECISION"

    if decision.kind == "KEEP":
        if sources.keep_reason_is_sufficient(item, decision):
            return "DECISION_EVIDENCE_COMPLETE"
        return "KEEP_JUSTIFICATION_INSUFFICIENT"

    if decision.kind in ("REVOKE", "MODIFY"):
        remediation = sources.remediation(item.item_id)
        if remediation is None:
            return "REMEDIATION_EVIDENCE_MISSING"

        verification = sources.latest_scoped_verification(item.item_id)
        if verification is None:
            return "VERIFICATION_MISSING"
        if verification.status == "UNKNOWN":
            return "PENDING_TARGET_VERIFICATION"
        if verification.matches_desired_state:
            return "VERIFIED_CLOSED"
        return "RESIDUAL_ACCESS_REQUIRES_ESCALATION"

    if decision.kind in ("ESCALATE", "EXCEPTION"):
        return "OPEN_ACTION_OR_EXCEPTION"

    return "UNCLASSIFIED_DECISION"


# Production also requires: anti-tamper, supersession, SoD,
# grant-source completeness, concurrency/idempotency,
# target scope, time skew, authorization state,
# privacy/retention, and exception policy.
~~~

**Principle:** If target/connector fails to respond, missing evidence does not equal DENY. Record **UNKNOWN** and assign an owner.

## 31. Metrics Measuring Evidence Quality

| Metric | Interpretation | Pitfalls |
|---|---|---|
| **Population coverage** | Valid review items / in-scope permissions at same as-of | Missing inventory shrinks denominator |
| **Identity correlation coverage** | Target accounts bound to right subject/owner | Unknown owner is not out-of-scope |
| **Reviewer authority coverage** | Decisions with authority evidence | Authenticated ≠ authorized reviewer |
| **Decision completion** | Items with valid current decision | Auto-KEEP is not business validation |
| **Reason quality** | Decisions with rationale, scope, and sufficient basis | Bulk "OK" has low value |
| **Decision timeliness** | Decisions before policy deadline | Extensions do not erase original due date |
| **Remediation closure** | Target reports required change applied | Connector ACK is not effective DENY |
| **Verified closure** | Readback covers exact action/resource/context | One test does not cover all paths |
| **Residual access age** | Time non-compliant access persists | Must start at JML effectiveAt if relevant |
| **Privileged evidence coverage** | Standing/eligible/JIT roles have full data | Active sessions alone miss PIM eligible |
| **NHA ownership coverage** | Service accounts have owners/purpose | Last-used does not prove validity |
| **Exception aging** | Age of unresolved exceptions | Approved exception is not fixed |
| **Data quality gap rate** | Items lacking snapshot/reviewer/verification | Separate unknown from pass |
| **Evidence integrity coverage** | Artifacts have provenance/version/digest | Digest does not prove completeness |
| **Regrant incidence** | Revoked permissions reappearing | Must fix IaC/directory sources |
| **Audit retrieval success** | Evidence retrievable per retention | Broken links hinder audit reconstruction |

### 31.1. Illustrative Formulas

~~~text
DecisionCompletionRate =
  COUNT(items with current valid decision)
  / COUNT(in-scope population items that are due)

VerifiedRemediationRate =
  COUNT(REVOKE/MODIFY items with verified target desired state)
  / COUNT(REVOKE/MODIFY items requiring target change)

PopulationCoverage =
  COUNT(target entitlement edges with valid review items)
  / COUNT(in-scope target entitlement edges as of same asOf)
~~~

Publish **denominators, as-of dates, exclusions, and data sources**. Do not compare periods solely by ratios if the list of apps/entitlements changed.

## 32. Runbook for Collecting an Evidence Package

1. **Lock scope/as-of:** Campaign ID, source systems, targets, subject kinds, entitlement kinds.
2. **Collect source snapshots:** HR/VMS, IdP/directory, IGA, cloud, local apps, PAM/PIM, workload registry.
3. **Reconcile population:** groups/nested roles, direct ACLs, ownerless accounts, coverage gaps.
4. **Normalize identity lineage:** map subject/account/role/resource with stable IDs.
5. **Collect reviewer authority:** manager hierarchy, service/data owners, delegation, and SoD.
6. **Collect decision events:** actors, reasons, actions, timestamps, source/policy versions.
7. **Find missing decisions:** escalate by risk, never auto-KEEP.
8. **Collect remediation:** desired state, request IDs, connector responses, partial failures.
9. **Verify targets:** readbacks, safe permission checks, tokens/sessions if policy requires.
10. **Collect exceptions/overdue:** risk owners, compensating controls, deadlines, escalations.
11. **Build manifest:** artifact refs, digest/provenance/version, coverage limitations.
12. **Protect data:** redaction, access controls, retention, no credential exports.
13. **Peer review:** inspect random samples and privileged/high-risk items.
14. **Audit handoff:** traceable to sources with controlled access permissions.

### 32.1. Store References Instead of Sprawling Copies

An evidence package need not duplicate millions of log lines or user secrets when controlled source repositories remain retrievable. However, **references must stay available with appropriate retention** during the audit.

## 33. Runbook for Handling Mismatches: Desired Differs from Effective

~~~mermaid
flowchart TD
    A["Mismatch detected<br/>Desired != Observed/Effective"] --> B["Confirm right subject, target,<br/>scope, asOf, and policy"]
    B --> C{"High-risk JML/incident<br/>requiring urgent block?"}
    C -->|Yes| D["Security/Risk escalation<br/>Reduce access per policy"]
    C -->|No| E["Trace grant provenance<br/>Group, role, ACL, token, session"]
    D --> E
    E --> F["Target remediation owner<br/>Fix source + apply access"]
    F --> G["Target readback<br/>Safe negative/positive checks"]
    G --> H{"Effective access<br/>matches desired state?"}
    H -->|Yes| I["Verified closure + evidence"]
    H -->|No/Unknown| J["Exception/owner/deadline<br/>Monitor + retry"]
    J --> F
~~~

Steps:

1. Verify identity/account mapping and authorization state to avoid acting on the wrong user.
2. Identify real grant source: role, nested group, direct ACL, attribute policy.
3. Inspect connector jobs, responses, and timestamps.
4. Determine whether tokens/sessions/local accounts still allow actions.
5. Route remediation to authorized owners; trigger security incident if urgent.
6. Apply changes in exact scope, protecting other valid engagements.
7. Test readbacks, recording `observedAt` and source.
8. Monitor for regrants from directories/IaC/controllers.
9. Maintain exceptions until met; never close just because a ticket says `Resolved`.

**Target outage ≠ authorization DENY.** If the API fails to respond, evidence status is **UNKNOWN**, never VERIFIED_DENIED.

## 34. Testing Evidence Pipeline Quality

| Test Scenario | Expectation |
|---|---|
| Target has direct ACL outside IGA | Population reconciliation detects gap |
| Nested group grants permission | Grant lineage exposes inheritance path |
| Reviewer became Leaver before decision | Decision authority invalid or requires reassignment |
| Reviewer self-KEEPs privileged role violating SoD | Blocked or requires independent review |
| Decision edited after clicking KEEP | Store both events and supersession |
| Mover post-snapshot yet pre-decision | Detect stale context and re-evaluate |
| Leaver prior to campaign due date | JML revoke takes precedence, no waiting for deadline |
| SCIM returns 202 yet target hasn't applied | Never auto-flip to verified |
| Old JWT still returns PERMIT post-revoke | Readback flags residual access |
| Inactive PIM eligible role | Scope still includes eligible assignment |
| Ownerless NHA holds production role | Finding + assign owner/risk review |
| Contractor has two engagements | Revoke baseless grants, retain valid portion |
| Collector failed to pull data for one day | UNKNOWN/coverage gap, do not pass |
| Snapshot CSV altered post-export | Integrity check fails |
| Evidence log contains raw token | Credential protection breach, handle immediately |
| Extension of dueAt lacks approver | Audit policy validation fails |
| Negative test uses wrong tenant/target | Cannot count as verified for right scope |
| Readback PASSes then access re-granted | Reconciliation detects regrant |
| End-of-period rights change mid-review | Preserve exact as-of and change events |
| Two collection sources have skewed timezones | Show time sources and clock skew |
| Unclear role semantics | Do not force reviewers to KEEP without data |
| Rarely used recovery service account | Do not auto-delete based on last-login |
| Artifact has hash yet census is incomplete | Evidence quality still fails completeness |

**Testing JSON schemas and checksums alone is insufficient.** Test logic for population, authority, SoD, remediation, and effective authorization.

## 35. Scenario A — 100% Campaign Missing Direct ACLs

**Context:** A CRM campaign has 800 items, all decided. The dashboard reports 100%. The audit discovers 70 direct ACLs granting `customer.export` were not imported into IGA because the connector only pulls group-based roles.

**Analysis:**

- **Decision completion may be accurate within the 800-item population.**
- Yet **population is incomplete**; coverage of all CRM access is unproven.
- The "100% complete" screenshot does not explain the 70 omitted grants.

**Resolution:**

1. Reconcile CRM's entitlement census against the IGA list.
2. Add direct grants, role inheritance, and source/target mappings.
3. Report coverage gaps, high-risk permissions, and investigation owners.
4. Assign data/application owners to review the 70 grants.
5. REVOKE/MODIFY invalid permissions and read back targets.
6. Improve connectors and out-of-catalog grant detection rules.
7. Store new results as **provenance-backed supplements**, without altering old campaign history.

**Lesson:** **100% of a selected sample does not mean 100% of actual access was reviewed.**

## 36. Scenario B — Reviewer Became Leaver Before Clicking KEEP

**Context:** A reviewer assigned via manager hierarchy terminated employment. The workflow account kept a valid login session and recorded a KEEP decision for `finance.admin` after the Leaver cutoff.

**Risk:** The record has an actor and timestamp, yet **authority is invalid**, and may even signal a policy-violating active account/session.

**Resolution:**

1. Check HR/VMS status at `decisionAt`.
2. Mark decision `AUTHORITY_UNVERIFIED`; do not auto-certify.
3. Preserve logs and review the reviewer's deprovisioning.
4. Reassign to an authorized independent reviewer.
5. Re-review the privileged access per policy and business need.
6. Handle the Leaver reviewer's sessions and accounts.
7. Retain old events with corrections/supersession, without deleting traces.

**Lesson:** **Authenticated actor does not guarantee authorized reviewer.**

## 37. Scenario C — Approved REVOKE Yet JWT Still Allows Export

**Context:** Data owner decides REVOKE `customer.export@tenant-A`. IGA removes the group via SCIM, dashboard reports remediation "Success", yet CRM has a direct ACL and an unexpired JWT access token. The API still PERMITs export.

**Resolution:**

- Keep the REVOKE decision and request ID as evidence a command was ordered.
- Classify remediation **PARTIAL/NOT_VERIFIED**.
- Trace lineage: directory groups, direct ACLs, local accounts, tokens/sessions.
- Remove baseless grants and handle active tokens per policy.
- Check Resource Server with safe DENY tests on exact tenant/action.
- Record timeline: `effectiveAt`, `SCIM appliedAt`, `verifiedAt`.
- If unblocked, keep exception/risk owner/mitigation.

**Lesson:** **Success of one connector does not prove all paths to the target are locked.**

## 38. Scenario D — Orphaned NHA Holding Production Permissions

**Context:** `svc-payments-recovery` runs rarely yet holds `vault.secret.admin`. Its creator became a Leaver; the team has not found a new owner. The review item was KEEPed because "recovery jobs must always run".

**Resolution:**

1. Verify whether the workload remains valid via deployments, runbooks, and DR tests.
2. Assign accountable technical and risk/data owners.
3. Assess least privilege required for recovery.
4. Review credentials known to the departed employee and plan rotation.
5. Restrict scope, JIT, and monitoring as appropriate.
6. Save decisions with rationale, expiry/review triggers.
7. If the service retires, deprovision with dependency checks and readbacks.
8. Neither delete merely for rare use nor retain unbounded privileges indefinitely.

**Lesson:** NHA evidence requires **service purpose, owner, and credential lifecycle**, not just last-login.

## 39. Scenario E — Expired Exception Marked Closed

**Context:** A cloud owner role needed removal yet depended on a migration. Security granted a 7-day exception. After 30 days the role remained; the campaign auto-displayed Completed because the exception was approved.

**Resolution:**

- Distinguish `APPROVED_EXCEPTION` from `VERIFIED_CLOSED`.
- Inspect originalDueAt, expiry, and extension history.
- Escalate to the risk owner upon exception expiration.
- Verify whether compensating controls remain effective.
- Schedule privilege reduction/role removal and verify targets.
- Check PIM eligibility, cloud sessions, and secret access.
- Report residual risk age in the audit package.

**Lesson:** **Time-bound risk acceptance is not itself evidence that remediation completed.**

## 40. Scenario F — Stale Snapshot Causes Wrong KEEP Post-Mover

**Context:** Snapshot locked on 12/01. User Moved out of Sales on 12/02. Reviewer used the stale snapshot to decide KEEP `sales.export` on 12/05; Mover policy required removing access from 12/02.

**Resolution:**

1. Preserve the 12/01 snapshot and 12/05 decision.
2. Reconcile against the Mover event and 12/02 effectiveAt.
3. Attach finding `STALE_DECISION` or supersession.
4. Revoke remaining Sales scope; check groups/direct ACLs/tokens.
5. Read back API for DENY in target tenant.
6. Improve event-driven reviews and reviewer routing.
7. Never alter the old snapshot to match current state.

**Lesson:** **Historical evidence must stay intact, yet current JML policy can invalidate old decisions.**

## 41. Scenario G — Hashed Yet Incomplete Logs

**Context:** Audit receives a CSV with SHA-256 and 500 action rows. However, the source collector dropped two days of data; the target admin has privileges to edit the database generating the CSV and can recompute the hash.

**Resolution:**

- Inspect collector health, coverage gaps, and clock/source details.
- Distinguish "no events observed" from "no actions occurred".
- Cross-check independent sources: IGA, target/API logs, change records, SIEM.
- Strengthen append-only/independent audit protection matching the threat model.
- Check entropy? No: the main issue is **source completeness and provenance**.
- Inspect accounts/entitlements affected during the log-loss window.
- Report findings and evidence confidence, never fabricating events.

**Lesson:** **A file with a valid hash can still contain incomplete or untrustworthy data.**

## 42. Scenario H — Access Removed Then Automatically Re-Granted

**Context:** Reviewer REVOKEs `project.editor` and target readback returns DENY. The next night, directory sync or an IaC controller re-creates the old role assignment.

**Resolution:**

1. Link the regrant event to the prior review item and resulting access.
2. Identify the true source-of-truth granting the role.
3. Fix group mappings, deployment policies, or IaC sources.
4. Re-revoke the permission and verify scope at the target.
5. Monitor/reconcile to catch future reappearances.
6. Note the earlier readback was **valid at check time**, not a perpetual guarantee.
7. Evaluate SLAs and control designs preventing regrants after Leaver/Mover.

**Lesson:** **Point-in-time verified closure requires controlling regrant sources and risk-appropriate monitoring.**

## 43. Self-Check Questions

**Question 1.** Why is a "100% reviewed" screenshot insufficient to prove access review effectiveness?

**Hint:** Must check population, authority, decisions, remediation, and target effective access.

**Question 2.** Does KEEP require justification?

**Hint:** Yes. Requires current need, scope, owner, policy, and appropriate review milestone.

**Question 3.** How does a REVOKE decision differ from `VERIFIED_DENIED`?

**Hint:** REVOKE is a decision; VERIFIED_DENIED is evidence the target denied access within tested scope.

**Question 4.** Does SCIM returning 200/202 automatically prove all tokens/local ACLs are invalidated?

**Hint:** No; depends on contract and requires readback/resource checks.

**Question 5.** Why is `asOf` needed in a population snapshot?

**Hint:** Distinguishes permission state at collection from changes occurring afterward.

**Question 6.** A reviewer is a manager who became a Leaver before deciding—can their KEEP stand?

**Hint:** No; requires authority at decisionAt and account/session investigation.

**Question 7.** Why does a service account need a technical owner in evidence?

**Hint:** For accountability over purpose, access, credentials, dependencies, and lifecycle.

**Question 8.** Does a CSV's SHA-256 prove export completeness of target permissions?

**Hint:** No; only supports artifact integrity, not completeness/accuracy.

**Question 9.** Target times out during readback—can access be recorded as blocked?

**Hint:** No. UNKNOWN/PENDING_VERIFICATION with owner and risk.

**Question 10.** Why review direct ACLs after removing a role group?

**Hint:** Direct grants can continue providing effective access.

**Question 11.** Contractor finishes contract A yet keeps B; what must evidence show?

**Hint:** A permissions blocked, B retained if policy-compliant.

**Question 12.** Are never-activated PIM eligible roles in review scope?

**Hint:** Likely yes, because capability to activate privileges still exists.

**Question 13.** Can an approved exception count as VERIFIED_CLOSED?

**Hint:** No; residual risk remains with separate tracking/expiry.

**Question 14.** Why not overwrite KEEP when a reviewer switches to REVOKE?

**Hint:** Audits need timelines, supersession, actors, and reasons for each event.

**Question 15.** Leaver at 17:00, DENY test at 17:06. Can we claim access vanished exactly at 17:00?

**Hint:** Not from that test alone; record exact observation times and proof limits.

**Question 16.** Why check for regrants after a role was revoked?

**Hint:** Directory sync/IaC automation can re-provision, bringing residual access back.

**Question 17.** Missing two days of audit logs—can we conclude no anomalous actions occurred then?

**Hint:** No. Absence of evidence differs from evidence of absence.

**Question 18.** Why must reviewers know the semantics of `APP-GRP-17`?

**Hint:** They must know which actions on which resources a role permits to make justified KEEP/REVOKE decisions.

## 44. Checklist for Implementing Access Review Evidence

- [ ] **Scope:** Does the campaign/control include applications, tenants, resources, environments, subject kinds, and asOf?
- [ ] **Population:** Does the entitlement census include roles, nested groups, direct ACLs, cloud grants, and target accounts?
- [ ] **Coverage gaps:** Are omitted systems, unknown owners, and failing connectors clearly stated?
- [ ] **Identity mapping:** Are canonical subject ↔ target account ↔ grant linked via stable IDs?
- [ ] **Snapshot:** Are collectedAt, observedAt, asOf, query/filter versions, and source references present?
- [ ] **Entitlement semantics:** Do reviewers understand what permissions a role grants, and on which resources?
- [ ] **Assigned/effective:** Do reports separate assigned access from effective permissions?
- [ ] **Reviewer:** Was authority verified via manager/resource/service owner at decisionAt?
- [ ] **Delegation:** Are delegators, scope, expiry, and history recorded?
- [ ] **SoD:** Are reviewer self-certifications and required exceptions checked?
- [ ] **Decision:** Do KEEP/REVOKE/MODIFY/ESCALATE/EXCEPTION carry actor, time, reason, and policy?
- [ ] **Event history:** Do edited decisions record supersession without overwriting?
- [ ] **KEEP:** Are business necessity and valid scope present, with no auto-KEEP on non-response?
- [ ] **Remediation:** Are desired state, owner, and target change/request IDs present?
- [ ] **Connector:** Are request/ack/applied, partial failures, and retries separated?
- [ ] **Readback:** Are actions/resources/tenants checked at targets, not just IGA desired state?
- [ ] **Unknown:** Are target errors or missing logs never treated as DENY?
- [ ] **Token/session:** Are JWTs/refresh tokens/PATs/local sessions checked per scope policy?
- [ ] **IdP/SSO/SCIM:** Are disables/group removals never assumed to be automatic full deprovisioning?
- [ ] **RBAC/ABAC/PBAC:** Are policies, attribute freshness, and PEP enforcement evidenced?
- [ ] **Joiner:** Do initial grants match effectiveAt and approvals?
- [ ] **Mover:** Is old access blocked without breaking valid access for other engagements?
- [ ] **Leaver:** Are revocations tied to HR/VMS milestones rather than campaign deadlines?
- [ ] **Contractor/guest:** Are sponsors/engagements and federation mappings accurate?
- [ ] **Privileged:** Are standing/JIT/PIM eligible/PAM/emergency grants reviewed?
- [ ] **Non-human:** Do workloads have technical owners, credential references, and independent lifecycles?
- [ ] **Exceptions:** Do exceptions have risk owners, approvals, expiries, compensating controls, and escalations?
- [ ] **Overdue:** Are decision, remediation, and verification overdue tracked separately?
- [ ] **Regrant:** Are IaC/directory/automation regrants monitored?
- [ ] **Integrity:** Are appropriate append-only/versioning/digests/provenance present?
- [ ] **Chain of custody:** Is it logged who collected, accessed, exported, and transformed evidence?
- [ ] **Privacy:** Are passwords/tokens/private keys and unnecessary PII excluded?
- [ ] **Audit package:** Are manifests, scope, coverage, limitations, and closure statuses present?
- [ ] **Metrics:** Are decision completion, verified closure, and residual access age separated?
- [ ] **Validation:** Are tests run for incomplete populations, wrong reviewers, stale snapshots, connector failures, and target PERMITs?
- [ ] **Independent evidence:** Are peer reviews or independent target sources used per risk?
- [ ] **Reporting:** Avoid writing "100% revoked" if unknown/excluded scope remains?
- [ ] **Final output:** Traceable from population to decisions, target changes, readbacks, and unclosed risks?

## 45. Conclusion

**Access review evidence** is an independently verifiable evidence chain proving that an access review **defined the right population, used sufficiently reliable data, routed to authorized reviewers, stored justified decisions, and executed permission changes at targets**. Evidence must encompass **snapshots, identity/account/entitlement lineage, reviewer authority and SoD, decision events, remediation, target readbacks, exceptions, provenance, integrity, and audit trails**.

**Never equate review complete, remediation complete, and verified effective access.** A campaign reporting 100% decisions can still miss direct ACLs, privileged/PIM eligible grants, ownerless service accounts, active sessions/tokens, or IaC-regranted permissions. **Coverage limits and unverified items** must be openly disclosed with owners, risks, and remediation deadlines.

Within the **Joiner–Mover–Leaver** lifecycle, evidence must link **HR/VMS events** with **IAM/IGA desired state, IdP/SSO, SCIM, RBAC/ABAC, PAM/PIM, non-human accounts, and actual enforcement at Resource Servers/targets**. When access loses its basis due to role changes, engagement termination, or review decisions, revocation is considered **verified** within a specific scope only when access is no longer accepted under policy and supporting evidence exists.

**A great Access Review Evidence dossier does not merely answer "who approved", but answers "which permissions were reviewed, why the decision was valid, what happened at the target, and which risks remain open".**
