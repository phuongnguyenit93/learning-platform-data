# Attestation in Access Recertification and IAM Lifecycle Management

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **attestation** within **access recertification**, distinguishing it from initial grant approval, technical reconciliation, runtime authorization, and revocation evidence.
2. Identify objects requiring certification: **identity, target account, role, group, permission, entitlement, resource scope, grant provenance, and effective access**.
3. Design a **review campaign** with scope, review cycle, data sources, snapshot/version, reviewers, deadlines, policies, escalation rules, and evidence.
4. Analyze the roles of **manager, application owner, data owner, sponsor, and security reviewer**, preventing self-attestation and rubber-stamp approvals for sensitive rights.
5. Distinguish **Certify/Keep, Revoke, Modify, Escalate/Investigate** outcomes and **no-decision** cases without implicitly treating silence as approval.
6. Understand how to use **RBAC, ABAC, IdP, SSO, directory, SCIM, PAM**, and actual application data to review true entitlements, including direct and inherited access.
7. Connect recertification with **Joiner–Mover–Leaver (JML)**, contractor expiry, rehires, and non-human identities to avoid retaining access after eligibility ends.
8. Build decision evidence, remediation workflows, readback, auditing, metrics, and tests to reduce **excess privilege** and **residual access**.

## 1. What Is Attestation?

In access governance, **attestation** is an accountable act of confirming that **an entitlement or set of entitlements under review remains appropriate for business need and policy at review time**, or determining that it must be changed or revoked.

**Access recertification** is the organizational process of bringing existing entitlements back under review periodically or by event. It typically comprises multiple parts: building inventory, selecting reviewers, collecting attestation decisions, handling exceptions, executing revocations, and verifying outcomes.

A typical attestation answers:

> “At review time, should An's account continue to hold the `FinanceReportExporter` role on the reporting system, within Branch A scope, and until when?”

The reviewer does not merely confirm that **the access exists**; they must confirm **whether a valid reason remains for it to keep existing**.

Example: Lan moved from Sales to Finance. The directory still shows Lan in group `crm-sales-exporters`. In the campaign, the application owner sees the role is no longer needed, selects `REVOKE`, and records a reason. IAM removes the membership, reads back permissions at the application, and checks related tokens/sessions. **The `REVOKE` decision is attestation evidence; the actual removal of access is separate remediation evidence.**

### 1.1. Attestation Is Not a Single Technical Operation

| Concept | Question | Subject/Evidence |
|---|---|---|
| **Access request** | What access is the user asking for? | Requester, entitlement, scope |
| **Initial approval** | Should new access be granted? | Approver, risk/SoD, request version |
| **Provisioning** | Has the target system received the access change? | Connector/target response |
| **Access inventory** | What entitlements does the account currently hold? | Directory, IAM, application |
| **Reconciliation** | Does actual access match desired state? | Source and target data |
| **Attestation** | Does the reviewer confirm existing access remains appropriate? | Authorized decision, rationale, snapshot |
| **Remediation** | Has required removal/modification been enforced? | Revoke/modify, readback |
| **Runtime authorization** | Should the current request be Permitted? | PEP/PDP, permission/scope/session |

**Attestation is a governance decision point; it does not automatically invalidate tokens, sessions, ACLs, or roles in an application.**

### 1.2. Not Every Click of “Keep” Is Trustworthy Certification

Someone clicking **Keep all** without knowing what a role contains, without seeing scope, or without authority to verify may finish portal clicks without proving review quality.

Attestation is valuable when reviewers receive **complete information, trustworthy sources, adequate time, clear policy, and personal accountability**. For sensitive privileges, risk-based review and independent checks are needed where appropriate.

## 2. Relationship to the Joiner–Mover–Leaver Identity Lifecycle

**Joiner–Mover–Leaver** is a continuous operational model, whereas recertification is a control layer that **detects and corrects access that is no longer appropriate**. Never wait for a quarterly campaign to revoke a departed worker's access.

### 2.1. Joiner

When someone joins the organization, IAM grants baseline access per birthright policy and extra entitlements via request/approval. The first recertification can confirm:

- Do roles match actual function after starting work?
- Has the account passed proper identity proofing/verification?
- Are there manual direct grants or groups outside policy?
- Does active access exceed contract or project scope?

A pre-provisioned account prior to start date must not automatically be treated as usable access before the Joiner becomes eligible.

### 2.2. Mover

When an employee changes departments, titles, or projects, old rights may linger in app-local roles or tokens. **The Mover workflow must proactively recompute access and revoke old entitlements** rather than waiting for a review campaign.

Attestation helps catch entitlements left unrevoked due to connector failures, nested groups, out-of-IGA grants, or source data drift.

### 2.3. Leaver

Once Leaver takes effect, accounts must be disabled/deprovisioned immediately per policy. If a Leaver's account or access still appears in a campaign:

- This is not simply a question of “does the manager agree to keep it?”
- Open an **exception/incident** and trigger **revoke/disable** per risk level.
- A reviewer must never choose `KEEP` to override an authoritative Leaver status.
- Check sessions, tokens, credentials, and separate privileged accounts where applicable.

**Attestation is not a mechanism to delay mandatory Leaver deprovisioning.**

### 2.4. Rehire and Contractor

Rehired individuals do not automatically regain all entitlements attested during a prior employment stint. Engagement/lifecycle version and the new role must be evaluated.

For contractors, the sponsor may need to confirm access remains valid **before contract expiration**. If a contract has ended yet the account remains active, handle it per the authoritative source rather than using a campaign Keep decision to extend contract terms.

## 3. Business Objectives of Access Attestation

A well-designed attestation program has clear objectives:

1. **Eliminate excess access:** users no longer need permissions for their duties.
2. **Reduce privilege creep:** old roles left behind after Mover or multiple projects.
3. **Detect ownerless access:** orphan accounts/entitlements or shadow admins.
4. **Control high privileges:** admins, secrets, production, sensitive data.
5. **Verify accountability:** an authorized party decides retention/removal.
6. **Manage exceptions:** items needing investigation have owners, deadlines, and remediation.
7. **Produce audit evidence:** who decided, based on what data, and how it was processed.
8. **Improve role mining/catalog:** surface overly broad roles or unclear mappings.
9. **Confirm time-bound grants:** project/JIT entitlements do not persist past expiry.
10. **Uncover control gaps:** targets lacking readback support or non-revocable tokens.

Attestation is not solely for audits. Quality decisions should drive **least privilege enforcement** at target systems.

### 3.1. Risk-Based Attestation Instead of “Everything Once a Year”

Frequency and depth should depend on:

- Sensitivity of data and actions.
- Privilege level (read, export, approve, admin, manage credentials).
- Workforce type: employee, contractor, guest, service principal.
- Churn in roles, units, or projects.
- Revocation window and technical enforcement capability.
- Applicable audit, legal, or regulatory requirements.
- Previously observed discrepancies or incidents.

There is no single global frequency required for every system. For example, production admin access may need more frequent review than a basic document-reading group, but exact policy must be defined by the organization.

## 4. What Objects Are Subject to Attestation?

A reviewer must know precisely **what is being certified**. Different entitlement layers can generate different review items.

### 4.1. Inventory Layers

| Object | Example | Review Question |
|---|---|---|
| **Identity/account** | Lan's SaaS account | Does the account still have an owner and usage need? |
| **Application assignment** | CRM access package | Should application access be kept? |
| **Role** | `InvoiceApprover` | Does the role match current responsibilities? |
| **Group membership** | `finance-exporters` | Does this member still belong in the group? |
| **Permission** | `invoice.export` | Is export truly needed or only read? |
| **Resource scope** | `projectId=PROJECT-A` | Is access limited to the right project/tenant? |
| **Direct grant/ACL** | Folder/dataset permission | Is there a grant path outside RBAC? |
| **Privileged assignment** | Cloud admin/PAM eligible role | Should eligibility/elevation remain? |
| **Delegated access** | Access to view someone else's inbox/project | Is delegation still valid and for the right subject? |
| **Workload entitlement** | Service principal reading secrets | Is the workload still running with a valid owner? |
| **Shared/local account** | Local admin on a server | Who uses it and how are credentials controlled? |
| **Session/API credential** | Personal token or SSH key | Is there a residual access path to address? |

A group name like `report-readers` may hide its scope. If the reviewer does not know which permissions the group enforces in the app, **there is insufficient basis to certify Keep**.

### 4.2. Direct, Inherited, and Effective Grants

A user may obtain `data.export` via:

- Direct role assignment in the application.
- Directory group synced via the IdP.
- Nested group in LDAP/AD.
- Role hierarchy in RBAC.
- Cloud IAM policy.
- Standalone resource ACL.
- Temporary/JIT grant.
- Token/API credential with independent scope.

Including only direct group assignments in a campaign can miss **effective privileges**. Review design must state **coverage and how inherited rights are resolved**.

### 4.3. Reviewing by Group vs. by Permission?

| Review Level | Advantage | Limitation |
|---|---|---|
| Group membership | Easy to extract from directory and add/remove via connector | Group name may not reflect real permissions |
| Application role | Matches what app owners understand | A role may be too broad or contain newly added permissions |
| Permission/action | Clear capability granted | High volume, hard to manage with a poor catalog |
| Effective access by resource | Accurate business scope | Needs engine/inventory and trusted attribute sources |
| Account/application access | Useful for platform inventory | Insufficient for sensitive in-app privileges |

In practice, approaches combine: managers review **application need**, data owners review **data scope**, and application/security owners review **roles and privileged permissions**.

## 5. What Is a Review Campaign?

A **campaign** is a review cycle with a defined scope, reviewers, deadlines, and processing rules. It can run periodically or be triggered by events.

### 5.1. Campaign Components

| Field | Meaning |
|---|---|
| `campaignId` | Review cycle identifier |
| `campaignType` | Manager, application, privileged, project, SoD... |
| `targetApplications` | List of applications/tenants |
| `populationRule` | Criteria selecting identities/accounts/grants |
| `riskScope` | High privilege, restricted data, contractor... |
| `snapshotTime` | Inventory capture timestamp |
| `snapshotVersion` | Data version or digest |
| `reviewerAssignmentRule` | How owners/reviewers are selected |
| `dueAt` | Decision deadline |
| `escalationPolicy` | Handling when no decision is provided |
| `decisionOptions` | Certify, Revoke, Modify, Investigate |
| `remediationPolicy` | Translating decisions into target changes |
| `closureCriteria` | Closure conditions, including exception handling |
| `retentionPolicy` | Evidence retention period and storage location |

### 5.2. Campaign Types

- **Manager review:** managers confirm which systems subordinates still need.
- **Application owner review:** owners evaluate roles/entitlements in an application.
- **Data owner review:** data owners confirm permitted users and data scope.
- **Privileged access review:** evaluates admin, production, break-glass, PAM.
- **Project/contractor review:** confirms project assignment, sponsor, and term.
- **Orphan account review:** locates accounts lacking owner/identity correlation.
- **Non-human identity review:** service accounts, workload roles, API keys.
- **SoD conflict review:** permission combinations that could break separation of duties.
- **Event-triggered review:** Mover, owner change, incident, role definition change.

A campaign may combine several review types. However, a data owner and a manager may **not share the same authority** to certify all permissions.

## 6. Who Has Attestation Authority?

### 6.1. Reviewers by Risk and Object

| Reviewer | Should Certify | Should Not Assume by Default |
|---|---|---|
| **Line manager** | Whether the user still needs the app for work | Knowing every technical app permission |
| **Application owner** | Roles and how permissions map | Knowing all current HR relationships |
| **Data owner** | Data scope, classification, purpose | Authority to approve production admin rights |
| **Project sponsor** | Project assignment and timeframe | Authority after the project ends |
| **Security/PAM owner** | High privileges, SoD, technical controls | Deciding business need for business owners |
| **Service owner team** | Whether workload still needs roles/API scopes | Keeping workloads indefinitely without review |
| **Compliance/auditor** | Evidence and control quality | Granting/revoking out-of-process if lacking authority |

A valid reviewer must be **authenticated** and **authorized** for the specific campaign/item. Successful SSO login does not prove they may certify every entitlement.

### 6.2. Self-Attestation

Users may confirm they **still use an application**, but should not serve as the sole certifier of their own sensitive admin privileges when policy requires independent control.

Risks:

- Anyone with an interest in keeping privileges may select Keep for convenience.
- A reviewer holds multiple accounts and self-reviews via an alias.
- Someone with `iam.role.assign` grants themselves a role and then certifies it.
- A role holds privileges the user does not fully understand.

Depending on policy, user self-declaration may act as a **signal**, followed by a final decision from a manager/data owner or security reviewer.

### 6.3. Delegation and Replacement Reviewers

When a reviewer is on leave or Mover, review authority may transfer via delegation having:

1. An authorized delegator permitted to delegate.
2. An authenticated delegate within the right tenant and risk scope.
3. Delegation start and end timestamps.
4. No resulting self-review or SoD conflict.
5. Auditing of both **the acting actor** and **the authority source**.
6. Decisions bound to the specific campaign item and snapshot.
7. No use of expired delegations to sign off later.

An email saying “I approve on their behalf” does not by itself create valid reviewer authority.

### 6.4. Reviewer Leaves the Organization Mid-Campaign

If a manager becomes a Leaver or loses authority:

- **Undecided** items must be re-routed.
- Late callbacks must not be accepted outside policy.
- Decisions already made before losing authority must be evaluated against **authority at decision time** and validity rules.
- Before enforcing an access-impacting decision, the workflow must still revalidate lifecycle/risk/current state.

Do not use a reviewer's current status to rewrite past decision history.

## 7. Data Reviewers Must See

Attestation has quality only when reviewers understand **existing access**, its purpose, and its impact.

### 7.1. Minimum Display Fields

| Information | Reason |
|---|---|
| Beneficiary identity and account | Avoid reviewing the wrong person or alias |
| Application, tenant, account purpose | Right system and usage context |
| Role/group/permission and description | Understand the capability held |
| Resource scope | Know project/unit/dataset boundaries |
| Direct/inherited grant | Understand where access originates |
| Grant source/provenance | Birthright, request, project, JIT, manual |
| Business justification/approval reference | Know initial need |
| Owner/sponsor/project assignment | Identify current accountability |
| Lifecycle/contract status and freshness | Spot Mover, Leaver, contract expiry |
| Risk/privilege class | Prioritize sensitive rights |
| Last used/last authenticated (if reliable) | Usage signal, not sole conclusion |
| Expiry/`validUntil` | Expiring or expired access |
| SoD conflict indicators | Spot conflicting duties |
| Snapshot/source timestamp | Know whether data is fresh |

### 7.2. “Last Used” Is Not Sole Proof

A role unused for 90 days might no longer be needed, or it could be an incident-response role used only when necessary. Conversely, daily use of access **does not prove the usage is legitimate**.

Reviewers should combine **job function, owner, tickets, scope, policy, and usage evidence**. Usage data needs clear source, coverage, and definitions: login differs from permission invocation; access token issuance differs from actual data reads.

### 7.3. Entitlement Descriptions Must Be Clear

An item showing only `grp-fin-003` is hard for a reviewer to evaluate. The catalog should clarify:

```text
Entitlement ID: ENT-FIN-EXPORT-003
Display name: Export financial reports
Application: Finance Analytics
Effective permissions:
  - finance.report.read
  - finance.report.export
Data scope:
  - BRANCH-A
Risk classification: HIGH
Owner: Finance Data Owner
Provisioning mapping:
  - SCIM Group finance-exporters
```

If role mappings changed after the campaign snapshot was created, reviewers need to know **which definition version they are deciding on**.

## 8. Campaign Snapshots vs. Current Data

### 8.1. Why Are Snapshots Needed?

A campaign lasts 14 days. During that period:

- Users may Mover/Leaver.
- Accounts may be disabled.
- Group memberships change.
- Roles may receive new permissions.
- A JIT grant may expire.
- Project owners change.

If the review UI always reads “live” data without recording a version, there is no way to know which permissions the reviewer saw when clicking Keep.

A **reproducible snapshot** proves the exact review object and decision basis.

### 8.2. Snapshots Must Not Become an Immutable Grant Source

A stale snapshot must not cause the workflow to **re-grant already revoked access**. Distinguish:

- `reviewSnapshot`: the state presented for certification.
- `currentActualAccess`: access currently existing at the target.
- `currentDesiredAccess`: access per current lifecycle/policy.
- `attestationDecision`: reviewer choice Keep/Revoke/Modify on the item.
- `remediationPlan`: changes aligned with the latest state.

For instance, the review snapshot shows `SalesReader`, and the reviewer selects Keep after the user moved to Finance. The system **must not re-grant `SalesReader`** simply because attestation selected Keep.

### 8.3. Two Ways to Handle Changed Data

1. **Rebase/reopen:** show the reviewer the updated snapshot and require re-confirmation.
2. **Apply with guard:** apply review outcomes only if current access, lifecycle, and policy still align.

The choice depends on risk level, but it must be transparent and tested. For high privileges, significant changes in role definitions or resource scope usually require re-review instead of silently applying an old decision.

### 8.4. Data Freshness and Completeness

Inventory data may be incomplete due to API pagination, restricted connector tokens, or unexpanded nested groups. Record **coverage and data quality**. A campaign with incomplete inventory cannot be declared “all access certified” merely because reviewers clicked every generated item.

## 9. Attestation Decisions

Systems may support various labels. The names below are an **illustrative business model**:

| Decision | Meaning | Next Processing |
|---|---|---|
| **CERTIFY / KEEP** | Access is judged still appropriate within viewed scope | Retain per current policy, schedule next review |
| **REVOKE** | Access is no longer needed or inappropriate | Send revoke command, readback |
| **MODIFY** | Access needs narrower scope/role change/time limit | Plan change, extra approval if needed |
| **ESCALATE / INVESTIGATE** | Reviewer lacks info or suspects access | Route to proper owner, processing deadline |
| **NOT_APPLICABLE / WRONG_OWNER** | Reviewer lacks authority/out of scope | Re-route, do not count as certified |
| **NO_RESPONSE** | No valid decision received | Remind/escalate per policy, do not treat as Keep |
| **REVIEW_BLOCKED** | Insufficient data, SoD, or security hold | Remediation/incident depending on risk |

### 9.1. Certify Is Not “Grant Extra Access”

When a reviewer chooses `KEEP`, the system confirms an **existing grant** remains appropriate. It is **not a new grant request** and does not expand scope or reactivate revoked privileges.

If current actual access no longer has the grant, a Keep decision from a stale snapshot **must not force the connector to re-add it**.

### 9.2. Revoke Must Yield a Technical Outcome

`REVOKE` is a governance decision. Afterwards:

1. Identify the exact target account, tenant, and grant provenance.
2. Check all remaining valid entitlement sources.
3. Revoke the assignment or block permission per policy.
4. Handle app-local roles, groups, and sessions/tokens as needed.
5. Read back target state.
6. Record `REVOKED_VERIFIED` or `EXCEPTION_OPEN`; do not auto-close simply upon sending the request.

### 9.3. Modify Must Specify the New Scope

For example, role `FinanceExporter` is certified as **needing read-only access**. The decision must specify changing from `invoice.read+export` to `invoice.read` and Branch A scope.

Do not record a vague `MODIFY` and keep the old role because the connector does not know what to change.

### 9.4. No Response Is Not Consent

Some processes define auto-remediation or default revoke when overdue, but **that is a policy-driven action**, not a real attestation decision made by a reviewer.

Similarly, auto-marking all unreviewed items as `CERTIFIED` to hit 100% completion is false reporting. Separate **reviewer decision**, **policy default action**, and **technical result**.

## 10. Evidence: What Must Attestation Prove?

Attestation evidence must answer:

1. **Who** reviewed the item?
2. Was the actor authenticated at the required assurance level and did they have **authority**?
3. Exactly **which identity/account/entitlement/scope** was reviewed?
4. **Which snapshot**, role version, and sources were displayed?
5. What specific **Keep, Revoke, Modify, or Investigate** decision was made?
6. **Why** does the decision fit business need?
7. When was the decision recorded and for how long is it valid?
8. Which policy/SoD/risk rules were applied?
9. Was there any delegation, override, or emergency exception?
10. After the decision, did remediation actions take place?
11. Was actual access read back and verified?
12. Did any JML change render the decision inapplicable?

Do not use a screenshot of “Campaign 100% complete” in place of item-level evidence when investigating specific access.

### 10.1. Example Evidence Event

```json
{
  "eventType": "ACCESS_ATTESTATION_DECIDED",
  "campaignId": "RECERT-2026-Q4-CRM",
  "reviewItemId": "REVIEW-ITEM-4502",
  "reviewSnapshotId": "SNAPSHOT-CRM-2026Q4-V3",
  "reviewItemVersion": 2,
  "subject": {
    "identityId": "IDN-2048",
    "targetAccountId": "CRM-U-782",
    "tenantId": "corp-vn"
  },
  "entitlement": {
    "entitlementId": "ENT-CRM-SALES-EXPORT",
    "targetRoleId": "SalesExporter",
    "resourceScope": ["BRANCH-A"],
    "grantSource": "ACCESS_REQUEST"
  },
  "reviewer": {
    "identityId": "IDN-MGR-301",
    "authorityType": "APPLICATION_OWNER",
    "authoritySnapshotReference": "AUTH-CRM-OWNER-V6",
    "authenticationEvidenceReference": "AUTHN-EVENT-301"
  },
  "decision": "REVOKE",
  "reasonCode": "MOVER_NO_LONGER_NEEDED",
  "comment": "No longer part of the Sales team",
  "policyId": "crm-access-recert-v4",
  "policyVersion": "4.2",
  "sourceLifecycleVersion": 73,
  "decidedAt": "2026-12-05T03:10:00Z",
  "correlationId": "IAM-RECERT-JOB-7811"
}
```

This is **illustrative data**; it is not a SCIM schema, XACML response, or mandatory structure for every IGA system. Apply data minimization to comments and do not record health/disciplinary data or unnecessary sensitive HR details.

### 10.2. Post-Remediation State Evidence

```json
{
  "eventType": "ACCESS_ATTESTATION_REMEDIATION_VERIFIED",
  "reviewItemId": "REVIEW-ITEM-4502",
  "correlationId": "IAM-RECERT-JOB-7811",
  "remediationAction": "REMOVE_ROLE",
  "targetSystem": "CRM_SAAS",
  "targetAccountId": "CRM-U-782",
  "targetRoleId": "SalesExporter",
  "requestState": "APPLIED",
  "targetRoleReadback": "REMOVED_VERIFIED",
  "appSessionReview": "VERIFIED_NO_ACTIVE_PRIVILEGED_SESSION",
  "effectiveAccessCheck": "DENIED",
  "verifiedAt": "2026-12-05T03:15:00Z"
}
```

The second record captures **technical evidence** linked to the attestation. Never record “session verified” if the application actually cannot supply session data; record `UNKNOWN` or an owner-assigned exception instead.

## 11. Attestation Evidence vs. Approval Evidence

Access may have a **valid approval at grant time** yet later cease to be appropriate. That is why recertification is needed.

| Aspect | Initial Approval | Attestation / Recertification |
|---|---|---|
| Timing | Before granting or elevating access | When access already exists and is brought up for review |
| Question | “May this access be granted?” | “Should this access **continue to be retained**?” |
| Object | Access request / proposed scope | Actual/desired access snapshot and grant |
| Reviewer | Approver per catalog and policy | Manager/app/data/security owner per campaign |
| Decision | Approve/Reject/Conditional | Keep/Revoke/Modify/Escalate |
| Evidence | Request version, approver, authority, policy | Review item, actual state, source, reviewer, rationale |
| Post-decision | Provision or reject | Revoke/modify, reconciliation, exceptions |
| Risk if missing | Wrongly granted from the start | Privilege accumulation and residual access over time |

**Once-approved access is not granted forever by default.** Conversely, clicking Keep during attestation cannot legitimize an out-of-policy direct grant or a Leaver account.

## 12. End-to-End Flow for a Recertification Campaign

```mermaid
flowchart TD
    A["Select target, risk, population, campaign scope"]
    B["Collect inventory + source provenance"]
    C["Resolve identity/account/tenant, nested access"]
    D{"Snapshot fresh and complete enough?"}
    E["Build review items + attach risk/owner"]
    F["Authenticate reviewer + verify authority"]
    G{"Decision?"}
    H["KEEP: record rationale, check policy"]
    I["REVOKE / MODIFY: plan remediation"]
    J["ESCALATE / NO RESPONSE: case + deadline"]
    K["Revalidate lifecycle, source version, current access"]
    L["Enforce revoke/modify at target"]
    M["Readback + effective access checks"]
    N{"Closure criteria met?"}
    O["Evidence, metrics, close or exception"]
    X["Fix collector / data quality / manual review"]
    A --> B
    B --> C
    C --> D
    D -->|"No"| X
    D -->|"Yes"| E
    E --> F
    F --> G
    G -->|"Keep"| H
    G -->|"Revoke/Modify"| I
    G -->|"Investigate/No response"| J
    H --> K
    I --> K
    J --> K
    K --> L
    K --> O
    L --> M
    M --> N
    N -->|"Yes"| O
    N -->|"Not yet"| X
```

Branches in the diagram show logical paths; **Keep** usually generates no new provisioning commands, while **Escalate** may only open a case rather than writing target changes. Implementations must separate workflows by decision type.

### 12.1. Standard Sequence

1. **Define campaign:** timing, population, risk, reviewer routing.
2. **Collect inventory:** all required targets with known coverage.
3. **Correlation:** map identity ↔ account ↔ entitlement ↔ tenant.
4. **Snapshot:** freeze the item set and display metadata.
5. **Source evaluation:** HR/contractor status, grant source, SoD, expiry.
6. **Assign reviewers:** authorized manager/owner/sponsor.
7. **Make decision:** Keep/Revoke/Modify/Investigate per item.
8. **Record evidence:** actor, authority, input version, decision, time.
9. **Revalidate:** compare against latest lifecycle/current access before remediation.
10. **Execute:** connector/SCIM/PAM/app role/ACL per specific grant.
11. **Readback:** target state and runtime access when feasible.
12. **Conditional closure:** rationale, evidence, exceptions, and owners.

### 12.2. Campaign Finished vs. Remediation Complete

An organization may have 100% reviewer responses, yet 15% of `REVOKE` items are still awaiting role removal. In that situation:

```text
Review decision completion: 100%
Remediation completion: 85%
Unverified revocation: 15%
Campaign closure: per closure criteria and exception policy
```

Never report “100% recertification succeeded” without specifying **which phase is complete**.

## 13. Attestation under RBAC and ABAC

### 13.1. RBAC

With Role-Based Access Control, reviewers typically inspect **role assignments** and the permissions those roles carry.

Example:

```text
Identity: Lan
Target account: CRM-U-782
Role: SalesExporter
Permissions:
    crm.contact.read
    crm.report.read
    crm.report.export
Resource scope:
    BRANCH-A
Source:
    SCIM Group crm-sales-exporters
Review decision:
    REVOKE (Mover out of Sales)
```

If reviewers only see the role name `SalesExporter` while the role was just modified to add `crm.contact.delete`, they may miss the real impact. Attach **role definition/version and effective permissions** at the snapshot.

### 13.2. ABAC

With Attribute-Based Access Control, a role may be valid yet still constrained by:

- Current department/project assignment.
- Tenant/branch/resource ownership.
- Data classification.
- Employment/contractor lifecycle.
- Grant validity window.
- Device/MFA assurance.
- Transaction-level SoD.

Attesting a `report.read` permission cannot conclude the user may read **all reports** if ABAC allows only assigned projects. Reviewers must therefore see **scope**, not just the action name.

### 13.3. Attestation Does Not Replace Runtime Decisions

A reviewer clicking Keep does not force the PDP to return Permit when a request violates resource scope, a disabled account, or missing token conditions.

```text
Attestation result: KEEP (approved role should be maintained)

Authorization request:
  subject.lifecycleState = TERMINATED
  action = invoice.approve
  resource.branchId = BRANCH-A

Runtime decision: DENY
```

**Business certification and authorization enforcement are two distinct layers.** Lifecycle guards must be enforced at runtime per policy.

## 14. What Do IdP, SSO, Directory, and SCIM Provide?

### 14.1. IdP/Directory

Directories can show group memberships or disabled accounts. IdPs support reviewer authentication and issuing claims. However:

- One person may have multiple accounts (user/admin/other tenants).
- Nested groups can create inherited privileges.
- Local accounts in SaaS do not necessarily appear in IdP inventory.
- Group claims in tokens can become stale after membership changes.

Inventory needs to track source, tenant, timestamp, connector privileges, and read completeness.

### 14.2. SSO Is Not Attestation

SSO (SAML/OIDC) allows a user to sign in to an application under authentication architecture. The fact that someone logged in and used the app does not prove access is still permitted by the data owner.

Likewise, the IdP dropping a group from new tokens does not prove **old app-local sessions** or direct grants lost access.

### 14.3. SCIM Users/Groups and Limitations

SCIM 2.0 can manage `User` and `Group` at target apps. One model maps roles from Groups:

```text
Identity Lan
  → IdP group finance-report-exporters
  → SCIM Group in SaaS
  → Application role FinanceExporter
  → Permission report.export
```

**SCIM does not define a universal attestation schema across all vendors**, nor guarantee every SaaS entitlement is represented as a Group.

After a Revoke decision, a SCIM client can remove the User from the Group if the endpoint supports it, but readback and assessment of app-local roles/tokens remain necessary.

### 14.4. SCIM PATCH Example to Remove Membership

```http
PATCH /scim/v2/Groups/scim-group-410 HTTP/1.1
Host: provision.example.org
Authorization: Bearer <redacted>
Content-Type: application/scim+json
Accept: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"scim-user-2048\"]"
    }
  ]
}
```

This is an illustrative example; verify **target User.id**, `Group.id`, tenant, and service provider PATCH support.

An HTTP 2xx proves the server processed the request per target semantics; **it does not by itself prove the effective role is gone or sessions were terminated**.

## 15. Multi-Source Entitlements: Do Not Wrongly Delete or Retain

A role can come from multiple sources:

```text
Identity: An
Role: ProjectReader

Grant A: Birthright for active employee (scope GENERAL)
Grant B: Access request for Project A (scope PROJECT-A)
Grant C: JIT support task (scope PROJECT-B, TTL 30 minutes)
```

If a reviewer chooses Revoke for **Grant B**, the system must know:

- Only Grant B lost its justification.
- Should the role remain because of Grant A or C in other scopes?
- Does a global app role inadvertently become broader than the union of valid scopes?
- From which group are target permissions mapped?
- Are there direct grants outside IAM?

### 15.1. Grant Provenance

Record:

| Field | Meaning |
|---|---|
| `grantId` | ID of each granted entitlement |
| `grantSourceType` | BIRTHRIGHT, ACCESS_REQUEST, PROJECT, PAM_JIT, MANUAL |
| `sourceReference` | Request/policy/project/ticket |
| `scope` | Unit/project/dataset/tenant |
| `validFrom/validUntil` | Validity window |
| `owner` | Owner of the grant |
| `entitlementMappingVersion` | Mapping to target role/group |
| `effectiveState` | Usable access state |

A review listing only `RoleName` without provenance may leave reviewers unsure which source to revoke.

### 15.2. Do Not Let “Reviewed” Hide Direct Grants

For example, the directory group is accurate, yet an app admin added the User directly to role `ExportAll`. A campaign reviewing only groups misses the direct grant.

Reconcile **actual target entitlements** against the catalog and approval/birthright sources. Unsourced entitlements require review and remediation, not default Keep.

## 16. High Privileges and Privileged Access Management

Production administration, domain admin, secrets, cloud IAM, payroll, and financial data rights can require deeper attestation than basic access.

### 16.1. Questions for Privileged Access

1. Is there a current business justification?
2. Can the user perform the job using **Just-Enough Access** instead of full-system admin?
3. Does the privilege need to be standing or should it use **Just-in-Time/PAM**?
4. Is the privileged account separated from the regular account and bound to the right identity?
5. Are there direct/indirect privileges through nested groups?
6. Are MFA, privileged session controls, and auditing in place when policy requires?
7. Are there SoD conflicts with self-approval or log administration?
8. Are there other credentials/tokens/API keys allowing PAM bypass?
9. Do the privileges have expiry, an owner, and frequent enough review?
10. Do sessions remain active after revocation?

### 16.2. Eligible vs. Active

Someone may be **eligible** to request elevation without yet being **active** in the admin role. Campaigns must distinguish:

- Attesting **eligibility** for the role in PAM.
- Attesting **standing activation** (if any).
- Reconciling **actual privileged sessions**.
- Reviewing independent credentials.

Certifying “eligible” does not mean elevated sessions are allowed to persist indefinitely.

### 16.3. Break-Glass Accounts

Break-glass accounts may need to remain ready for incidents per policy, yet still require reviewing owners, credential protection methods, usage monitoring, activation counts, expiry/rotation, and post-use audit evidence.

Do not treat “rarely used” as a reason to auto-delete an emergency account without assessing operational risk; nor leave accounts unowned or unaudited.

## 17. Attestation for Service Accounts and Workload Identities

**Non-human identities (NHI)** such as microservices, CI/CD runners, integration bots, scheduled jobs, or service principals require dedicated review practices.

A workload may have no HR employee record. Evidence can be based on:

- Service/workload principal ID.
- Accountable owner team and sponsor.
- Integration purpose and dependencies.
- Application/data/API owner.
- Tenant, environment, audience, permission/scope.
- Credential type and expiration.
- Last activity/usage with explicit limitations.
- Pipeline/service inventory, service lifecycle.
- Secret rotation, managed identity, or federation policy.
- Deployment/decommission status.

### 17.1. When the Owner Becomes a Leaver

Suppose the creator of `billing-sync-job` leaves. Do not auto-delete the job if billing still depends on it; nor leave the Leaver's personal secrets in place.

The reviewer/service owner should:

1. Identify the accountable owner team.
2. Revoke the departed employee's personal access.
3. Inspect credentials that person knew/managed and rotate where needed.
4. Recompute least-privilege API scope.
5. Confirm the workload is still running for a valid purpose.
6. Decommission when no longer needed or when access cannot be safely governed.
7. Record evidence and readback.

### 17.2. Short Token TTL Does Not Prove Correct Entitlement

A service principal can continuously obtain new 10-minute access tokens. If `cloud.admin` remains permanently assigned, a short token TTL does not solve overprivilege.

Attestation must inspect **the authorization grant and ongoing credential-issuance capability**, not merely the current token.

## 18. Post-Attestation Remediation: Actual Revocation Workflow

### 18.1. State Machine

```mermaid
stateDiagram-v2
    [*] --> ITEM_CREATED
    ITEM_CREATED --> ASSIGNED
    ASSIGNED --> REVIEWED_KEEP: Keep
    ASSIGNED --> REVIEWED_REVOKE: Revoke
    ASSIGNED --> REVIEWED_MODIFY: Modify
    ASSIGNED --> INVESTIGATION_REQUIRED: Investigate
    ASSIGNED --> OVERDUE: No response by deadline
    REVIEWED_KEEP --> CLOSED_WITH_EVIDENCE: Policy still valid
    REVIEWED_REVOKE --> REMEDIATION_PENDING
    REVIEWED_MODIFY --> REMEDIATION_PENDING
    REMEDIATION_PENDING --> CHANGE_APPLIED
    REMEDIATION_PENDING --> EXCEPTION_OPEN
    CHANGE_APPLIED --> READBACK_PENDING
    READBACK_PENDING --> REVOKED_OR_MODIFIED_VERIFIED
    READBACK_PENDING --> EXCEPTION_OPEN
    EXCEPTION_OPEN --> READBACK_PENDING: Remediation and retry
    REVOKED_OR_MODIFIED_VERIFIED --> CLOSED_WITH_EVIDENCE
    INVESTIGATION_REQUIRED --> ASSIGNED: Re-route after clarification
    OVERDUE --> ASSIGNED: Escalation or reassign
    CLOSED_WITH_EVIDENCE --> [*]
```

This is an illustrative state model. An organization may use different names, but it must distinguish **decision made**, **command dispatched**, **target applied**, and **effective access verified**.

### 18.2. Readback at Each Layer

| Layer | Verification |
|---|---|
| IAM/IGA | Decision matches item and remediation status |
| Directory/IdP | Membership/role changed |
| SCIM | User/Group resource reflects the operation |
| Application | App-local roles, ACLs, permissions, and scope match |
| PAM | Whether privileged sessions/activations remain or ended |
| Token/session | Whether stale privileges can persist in tokens/sessions |
| Runtime authorization | API/PEP denies actions violating desired state |
| Audit | Correlation between decision and outcome evidence |

**A connector reporting HTTP 204 does not automatically close all layers.**

### 18.3. Do Not Revoke the Entire Role If Another Grant Remains Valid

If a reviewer decides to Revoke one project grant while the role is also maintained via another valid grant source with matching scope, recompute the effective assignment and remove only what lost eligibility.

However, if the app cannot express narrow scopes and therefore leaves global access, that is **overprovisioning** requiring remediation or an exception—never use another grant as an excuse to retain global privilege.

### 18.4. Transactions and Partial Failures

A campaign touches 3 targets: directory, SaaS A, and SaaS B. Revoking successfully in the directory while failing in SaaS B must report **PARTIAL_REMEDIATION** and open a case with an owner and SLA.

Do not auto-roll back by re-granting access in the directory if doing so restores out-of-policy privileges; design compensation aligned with safety and consistency.

## 19. Rules for Handling Unanswered Campaign Items

### 19.1. Why Do Reviewers Not Respond?

- Notification emails did not arrive.
- Reviewer became Mover/Leaver or is no longer the owner.
- Inventory fails to explain entitlement meaning.
- Manager does not know which apps an employee uses.
- Access belongs to an app outside the reviewer's scope.
- High item volume causes review fatigue.
- Bad/missing data makes the reviewer hesitant to certify.
- Portal or IdP experienced an outage.

**No response does not mean access is unneeded**, nor should it count as a Keep certification.

### 19.2. Controlled Escalation

Policies may define:

1. Reminding accountable parties before the deadline.
2. Re-routing when a reviewer loses authority.
3. Routing to app owner/data owner if manager lacks context.
4. Elevating priority for admin/high-risk access.
5. Opening an exception with owner and timeframe when overdue.
6. Applying pre-approved default handling, such as risk-based suspend/revoke when justified.
7. Explicitly recording automated policy actions, **never labeling them reviewer-certified**.

There is no universal rule that “every overdue item must be revoked” across all systems. For critical operations or service accounts, blind revocation can cause outages; yet keeping unreviewed access indefinitely also creates risk. Use risk-based policy and risk-mitigation measures.

### 19.3. When a Reviewer Lacks Information

A reviewer choosing `INVESTIGATE` should open a case to query the right owner with a deadline; do not force them to click Keep/Revoke merely to boost completion rates.

If a group lacks a description or has a broken mapping, fix the catalog/inventory and reopen the item.

## 20. Consistency, Late Events, and Race Conditions

A review campaign can run for days while HR events and provisioning remain active.

### 20.1. Mover Event Arrives After Snapshot

```text
01/12  Campaign snapshot: Lan has CRM SalesExporter.
03/12  HR Mover: Lan moves to Finance; IAM revokes Sales.
05/12  Reviewer opens snapshot item, selects KEEP.
06/12  Campaign worker processes decision.
```

If the worker treats Keep as an Add Group command, Sales privileges may be **resurrected**. Correct design: Keep certifies access only if it **remains valid and currently present**; the worker must check latest lifecycle/actual state before any write.

### 20.2. Concurrent Revoke and New Request

An entitlement is marked Revoke by a reviewer while a new access request has already received valid approval for the same role/scope. Do not blindly wipe all grants and cause disruption; determine:

- Which grant did the reviewer revoke?
- Which source did the entitlement come from?
- Was the new request approved by policy/owner after the review snapshot?
- Did Mover/Leaver invalidate both?
- Should target assignment be the union of remaining valid grants or denied due to a security hold?

### 20.3. Idempotency and Callback Replay

If a worker executes a revoke and times out, it cannot assume the command failed. It must:

1. Read back target state.
2. Check current policy/desired state.
3. Retry with backoff and limits where needed.
4. Block stale callbacks from reverting newer decisions.
5. Record evidence with `campaignId`, `itemId`, `decisionVersion`, and `jobId`.
6. Never re-add a role revoked due to Leaver via retries from an old snapshot.

### 20.4. Time-of-Check / Time-of-Use

A reviewer confirms access at 09:00; at 09:05 HR changes the user's status; at 09:10 the connector executes. The system must revalidate **mandatory lifecycle guards** before execution and use versioning/transactions per platform capability.

## 21. Pseudocode for Building Review Items and Enforcing Decisions

### 21.1. Creating Review Items

```text
function createRecertificationCampaign(scope, snapshotAt):
    actualAccess = collectTargetInventory(scope)
    hrState = collectAuthoritativeLifecycleStates(scope)
    grantSources = collectKnownGrantProvenance(scope)

    if inventoryCoverageUnknownOrInsufficient(actualAccess):
        createDataQualityException()
        return CAMPAIGN_NOT_READY

    items = []

    for access in actualAccess:
        identity = correlateAccountWithStableId(access.account)
        if identity is ambiguous:
            openCorrelationException(access)
            continue

        effective = expandDirectAndInheritedAccess(access)
        owner = resolveReviewerByPolicy(
            identity, effective, hrState, scope.reviewPolicy
        )

        if owner is missing or unauthorized:
            createReviewerAssignmentException(access)
            continue

        item = immutableReviewItem(
            campaignId = scope.id,
            identityId = identity.id,
            targetAccountId = access.account.id,
            targetTenant = access.tenant,
            entitlement = effective.entitlement,
            resourceScope = effective.scope,
            grantProvenance = grantSources.for(access),
            lifecycleSnapshot = hrState.for(identity),
            reviewerId = owner.id,
            snapshotAt = snapshotAt,
            snapshotVersion = actualAccess.version
        )

        items.add(item)

    persistItemsAndCoverageEvidence(items)
    return CAMPAIGN_READY
```

This is **pseudocode**, not runnable production code. An inventory source might provide only roles without computing effective permissions; in that case document the limitation rather than pretending full expansion occurred.

### 21.2. Safely Recording a Decision

```text
function recordAttestationDecision(itemId, reviewer, decision, reason):
    item = loadCurrentReviewItem(itemId)

    if item.status != ASSIGNED:
        return REJECT("INVALID_REVIEW_STATE")

    if not authenticateReviewer(reviewer):
        return REJECT("REVIEWER_NOT_AUTHENTICATED")

    if not hasReviewAuthority(reviewer, item, trustedNow()):
        return REJECT("REVIEWER_NOT_AUTHORIZED")

    if decision == KEEP and item.isHighRisk and reason is missing:
        return REJECT("JUSTIFICATION_REQUIRED")

    saveImmutableDecisionEvent(
        itemId = item.id,
        campaignId = item.campaignId,
        itemVersion = item.version,
        snapshotDigest = item.snapshotDigest,
        reviewerIdentityId = reviewer.identityId,
        authorityEvidence = reviewer.authorityEvidence,
        decision = decision,
        reason = reason,
        policyVersion = item.reviewPolicyVersion,
        decidedAt = trustedNow()
    )

    if decision in [REVOKE, MODIFY]:
        enqueueRemediationWithVersionGuards(item.id)

    return DECISION_RECORDED
```

### 21.3. Executing Remediation with Version Guards

```text
function remediateRecertItem(itemId):
    item = loadCurrentReviewItem(itemId)
    decision = loadLatestValidDecision(itemId)

    if decision not in [REVOKE, MODIFY]:
        return NO_CHANGE_REQUIRED

    identity = resolveAuthoritativeIdentity(item.identityId)
    currentLifecycle = loadLatestLifecycle(identity.id)
    actual = readCurrentTargetAccess(item.target)

    if actual is UNKNOWN or mappingAmbiguous(actual):
        openConnectorOrCorrelationException()
        return

    desired = recomputeDesiredAccessFromAllValidSources(
        identity, item.target, currentLifecycle
    )

    plan = deriveSafeChangeFromDecisionAndDesired(
        item, decision, actual, desired
    )

    if plan.needsIndependentApproval:
        openReviewOrApprovalCase()
        return

    if itemOrLifecycleVersionChangedSincePlan:
        return REEVALUATE

    executeIdempotentTargetChange(plan)
    readBackTargetAndEffectiveAuthorization(plan)
    recordVerifiedStateOrException()
```

**Do not write workflows as “if decision == REVOKE then remove every group of user”**: that easily deletes other valid privileges and causes disruption.

## 22. Audit Trail and Evidence Integrity

### 22.1. Key Events

```text
CAMPAIGN_CREATED
INVENTORY_COLLECTED
REVIEW_SNAPSHOT_CAPTURED
REVIEW_ITEM_ASSIGNED
REVIEWER_AUTHORITY_VERIFIED
ATTESTATION_DECIDED_KEEP
ATTESTATION_DECIDED_REVOKE
ATTESTATION_DECIDED_MODIFY
ATTESTATION_ESCALATED
REVIEW_ITEM_OVERDUE
REMEDIATION_REQUESTED
REMEDIATION_APPLIED
TARGET_READBACK_VERIFIED
EFFECTIVE_ACCESS_DENIED
REMEDIATION_EXCEPTION_OPENED
EXCEPTION_RESOLVED
CAMPAIGN_CLOSED
```

Systems do not necessarily share identical event names. Ensure **review history is never overwritten by the final state**, because investigations need to know who originally chose Keep before a decision changed.

### 22.2. Identity Binding and Source Trust

Evidence must bind the reviewer identity to the authenticated session and authority snapshot. A displayed email address does not by itself prove the reviewer was authenticated or authorized.

HR/contractor data, entitlement catalogs, and target inventories require **source version/timestamp**. Without them, reviews cannot claim to rely on current data.

### 22.3. Hashing, Signatures, and Immutable Storage

A hash of the snapshot can detect content tampering:

```text
snapshotDigest = SHA256(canonicalSerialize(reviewItemSnapshot))

attestationEvidence = {
    campaignId,
    reviewItemId,
    snapshotDigest,
    reviewerIdentityId,
    reviewerAuthorityReference,
    decision,
    decidedAt,
    decisionPolicyVersion
}
```

Serialization must be properly canonicalized. A hash alone does not prove **who** performed the review or held authority. Where log tamper-resistance is required, use append-only, WORM, signatures/HMAC per trust model, an independent audit sink, and proper key management.

### 22.4. Retention and Privacy

Retain evidence per organizational/legal requirements, contracts, and legal holds where applicable; **there is no single universal retention period**.

Avoid storing passwords, refresh/access tokens, session cookies, private keys, or unnecessary HR records. Restrict viewing of reviewer comments and identity attributes. Someone able to modify roles should not simultaneously be able to quietly delete review evidence.

## 23. Reconciling Desired vs. Actual Access After Attestation

### 23.1. Drift Matrix

| Attestation / Desired | Actual | Meaning | Action |
|---|---|---|---|
| Keep, eligible | Role still matches scope | Compliant within check scope | Record Keep and next review schedule |
| Revoke | Role still present | **Unremediated excess access** | Revoke, readback, exception/SLA |
| Modify to narrow scope | Role remains global | **Overprivileged** | Block/fix scope or keep case open |
| Revoke | Role removed, old token still works | **Residual access** | Invalidate/deny at runtime, verify |
| Keep from old snapshot | User is Leaver | **Decision not applicable** | Do not keep/re-grant; deprovision |
| No response | Role still active | **Not certified** | Escalate/default action per policy |
| Revoke one grant | Another grant remains valid | May not be drift | Verify provenance and scope |
| Role removed | Session holds permissions | Drift between config and runtime | Session/token policy |
| Ownerless | Service principal holds admin | **Orphan/ownership risk** | High-priority review, protect, or revoke |
| Incomplete inventory | Actual unknown | **Unknown** | Fix collector, do not claim verified |
| Role certified | Direct ACL outside review remains broad | **Coverage gap** | Expand inventory/campaign |

### 23.2. Distinct Outcome Levels

| State | What Is Proven |
|---|---|
| `REVIEW_ASSIGNED` | Item assigned to the right reviewer |
| `DECISION_RECORDED` | Reviewer made a decision |
| `DECISION_VALIDATED` | Authority, snapshot, and policy satisfied |
| `REMEDIATION_REQUESTED` | Change command dispatched |
| `TARGET_APPLIED` | Target system acknowledged application |
| `TARGET_STATE_VERIFIED` | Readback matches desired role/scope |
| `EFFECTIVE_ACCESS_VERIFIED` | Runtime enforcement aligns within scope |
| `EXCEPTION_OPEN` | Insufficient evidence, currently being handled |
| `CLOSED_WITH_EVIDENCE` | All policy closure criteria achieved |

**Never use `DECISION_RECORDED` as a substitute for `EFFECTIVE_ACCESS_VERIFIED`.**

## 24. Metrics for Evaluating an Attestation Program

| Metric | Meaning |
|---|---|
| **Review coverage** | Share of actual in-scope accounts/grants included in the campaign |
| **Reviewer assignment coverage** | Share of items with an authorized reviewer |
| **On-time decision rate** | Share of items decided on time |
| **No-response rate** | Items unhandled by reviewers |
| **Keep/Revocation/Modification rates** | Decision distribution by risk/target |
| **Auto-close/default-action rate** | Share of items closed by policy rather than a reviewer |
| **Remediation completion rate** | Share of Revoke/Modify decisions executed |
| **Remediation latency P50/P95** | Time from decision to target verification |
| **Exception age** | Duration discrepancies remain open |
| **Excess privilege discovered** | Number of excess rights identified |
| **Unowned/Orphan account count** | Accounts lacking owner/identity |
| **Privileged access attestation coverage** | Coverage of high-privilege access |
| **SoD violation discovery** | Conflicting access detected via review |
| **Stale/incorrect inventory rate** | Snapshot and source quality |
| **Residual access after revoke** | Privileges/tokens still usable after removal |
| **Reviewer rubber-stamp signals** | E.g., ultra-fast Keep all or missing rationale |
| **Reopen/rework rate** | Items re-reviewed due to changed data or policy |
| **Evidence completeness** | Whether actor/authority/snapshot/decision/readback are complete |

KPIs must specify **denominator, campaign boundaries, timestamp, source/target, and verification criteria**. Program quality cannot be judged solely by the count of Keep clicks.

### 24.1. Detecting Rubber-Stamp Attestation

A reviewer processing 5,000 items in one minute, all Keep with no rationale, may be a risk signal. Analyze:

- Was a policy-permitted bulk action used?
- Was entitlement data actually displayed in full?
- Did the reviewer hold sufficient authority and understand the objects?
- Were SoD/privileged roles included among them?
- Do decisions diverge from Mover/Leaver history and usage evidence?

Do not conclude fraud solely from click speed; investigate, improve workflows, and reduce review fatigue.

## 25. Testing Access Attestation

### 25.1. Test Matrix

| Scenario | Expected Result |
|---|---|
| Authorized reviewer selects Keep on valid role | Decision saved with snapshot/version |
| Reviewer lacks permission for another tenant | Rejected at API, not just UI |
| User self-reviews admin role when policy requires independence | Blocked/escalated |
| Expired delegation | Cannot decide on behalf |
| Approver/reviewer becomes Leaver | Pending items re-routed |
| Blank role description or ambiguous mapping | Data quality exception, no forced Keep |
| Campaign snapshot misses a paginated group | Coverage check detects gap |
| Nested group creates admin privilege | Effective access inventory includes it or states limit |
| User Mover after snapshot, reviewer picks Keep on old role | No re-grant, revalidation guard blocks |
| User Leaver yet campaign still sees User | Deprovision/incident, cannot retain |
| One grant Revoked while another valid source holds same role | Recompute desired, no wrongful deletion |
| Reviewer picks Modify to narrow scope | Target holds privileges only in new scope |
| Revoke hits connector timeout | Readback and bounded retry, not auto-verified |
| Role removed, old JWT still grants access | Residual access detected |
| No response past due | Escalate/default action per policy, not marked “certified” |
| Bulk Keep on sensitive entitlement | Policy/approval and evidence checks enforced |
| Service principal lacks owner | Owner review or exception, no auto-Keep |
| Direct SaaS grant outside IGA | Reconciliation detects it |
| Application role modified after snapshot | Version check/reopen when policy requires |
| App-local token remains active after Leaver | Runtime deny/revoke or exception |
| Reviewer sends v1 callback after item reached v2 | Stale decision rejected |
| Multi-tenant same email across two accounts | Correlation uses stable target account/tenant |
| Evidence scope edited after decision | Integrity/snapshot mismatch detected |
| Review campaign has all decisions yet revokes pending | Do not report remediation complete |

### 25.2. Positive/Negative Testing

**Positive tests** confirm authorized reviewers see accurate data, make decisions, and remediation proceeds per policy.

**Negative tests** confirm unauthorized users, incomplete data sources, sensitive roles, Leaver accounts, or stale callbacks cannot bypass controls to retain access. Test backend APIs, worker queues, and reconciliation—not only UI behavior.

### 25.3. Boundaries and Clocks

Test cases:

- Campaign due date matching the exact instant the reviewer acts.
- Deadlines across different timezones/offsets.
- Delegation with `validUntil`, decision right at the boundary.
- Grant/JIT expiring between opening UI and clicking Keep.
- HR Mover/Leaver arriving between approval and target write.
- Directory/SCIM replica updating slowly.
- Role definition changing mid-campaign.
- Connection lost during revoke when target may already have processed it.

Use **trusted server time** and snapshots/versions rather than relying on client clocks.

## 26. Practical Scenario: Everything Marked “Certified” Yet Residual Access Persists

**Context:** An enterprise uses HRIS, IdP SSO, SCIM, and CRM SaaS. Governance runs a quarterly campaign for CRM accounts, assigning managers to review app access and application owners to review export privileges.

### 26.1. Timeline

```text
01/12  Campaign snapshot:
       - Minh: CRM SalesExporter, BRANCH-A.
       - Lan: CRM ReportReader, PROJECT-A.
       - billing-sync-job: CRM API Writer, owner = Minh.
       - A direct app-local admin role held by Minh
         was not collected by SCIM inventory.

03/12  HR Mover: Minh moves from Sales to Finance.
       IGA removes Sales group at IdP.
       CRM retains direct role + old token.

04/12  Former manager opens snapshot, clicks Keep all.
       Does not inspect SalesExporter role mapping.

05/12  Application owner selects REVOKE SalesExporter
       for Minh; SCIM Group removal job gets 204.

06/12  Campaign report: 100% items completed.
       No runtime role/token readback performed.

07/12  HR Leaver: Minh leaves the company.
       An old personal token and the service principal
       once managed by Minh still hold CRM access.

08/12  Auditor finds export API still returns Permit
       via Minh's token and the local admin role
       that was omitted from review.
```

### 26.2. Analysis Questions

1. Does “Keep all” on 04/12 prove `SalesExporter` remained valid after Mover?
2. Why can a reviewer not certify merely by looking at a role name?
3. Does the former manager remain an authorized reviewer after Mover?
4. Which layer of revocation does HTTP 204 on SCIM Group removal prove?
5. Why does 100% items completed not mean 100% remediation?
6. What vulnerability does a local admin role outside SCIM inventory create?
7. How must an app token still active after Leaver be handled and verified?
8. Should service principal `billing-sync-job` be deleted immediately just because Minh left?
9. What evidence is required to properly close the case?
10. How should the campaign and provisioning/reconciliation be improved?

### 26.3. Solution Approach

**Step 1 — Check review freshness.** The 01/12 snapshot showed Minh as SalesExporter, but the 03/12 HR Mover may have invalidated that access. When the manager picked Keep on 04/12, the workflow should have warned that lifecycle changed and revalidated before accepting/routing the decision.

**Step 2 — Assign the right reviewers.** The manager can certify job need, while the application/data owner must evaluate export privileges and scope. A former manager after Mover does not automatically retain authority to approve all of Minh's entitlements under the new org structure.

**Step 3 — Do not equate API success with verified revocation.** SCIM 204 is only the response to one Group operation. Read back app-local groups/roles, sessions/tokens, and API access within verification scope. Local admin roles absent from SCIM inventory must be added via another app API/connector.

**Step 4 — Terminate Leaver access at cutoff.** IAM must disable IdP and app-local accounts, revoke sessions/tokens/API keys, and handle privileged accounts. Never wait for the next campaign or use stale Keep decisions to re-grant access.

**Step 5 — Dedicated workload handling.** `billing-sync-job` needs an owner team, dependency review, secret rotation, and least privilege. Do not blindly delete a job still needed by the business; yet never leave personal credentials or unowned admin permissions.

**Step 6 — Honest evidence and reporting.** Record campaign snapshot/version, reviewer/authority, per-role decisions, HR Mover/Leaver events, grant provenance, SCIM responses, app-local role state, token/session outcomes, and exceptions. Report **review completion**, **remediation verified**, and **inventory coverage** separately.

**Step 7 — Preventive improvements.** Add version guards, owner-based reviewer routing, role/permission descriptions, direct-grant inventory, app-local token revocation, continuous JML reconciliation, and evidence-based closure criteria.

### 26.4. True/False Exercise

1. “Attestation is when a reviewer confirms access remains appropriate or requests changes/revocation.”
2. “A reviewer choosing Keep proves the role has been provisioned accurately at the application.”
3. “Access recertification can be periodic or event-triggered.”
4. “An effective Leaver can retain access if a manager in the campaign clicks Keep.”
5. “A review snapshot shows exactly which data the reviewer saw.”
6. “Old snapshots should be used to automatically re-grant a role revoked due to Mover.”
7. “Access inherited via nested groups may need to be reviewed as effective access.”
8. “User email and target account ID are always equivalent.”
9. “A role coming from multiple grant sources must be distinguished.”
10. “A Revoke decision automatically invalidates tokens/sessions across all SaaS apps immediately.”
11. “No response is not a reviewer's Keep certification.”
12. “A policy may define an overdue default action, but must report it as an automated action.”
13. “An application owner can understand technical roles better than a manager.”
14. “Last used is a helpful signal but does not by itself prove access is valid.”
15. “One person holding two accounts may not constitute two independent reviewers.”
16. “SCIM `Group.members` does not represent every direct grant in every application.”
17. “A service principal does not necessarily have an HR employee lifecycle, but it must have an owner.”
18. “Readback in the directory guarantees old API JWTs are blocked.”
19. “Review completion and remediation completion must be measured separately.”
20. “Reviewers may need to see scope/tenant and permission mappings, not just group names.”
21. “If inventory is incomplete, do not report 100% of all access was reviewed.”
22. “An attestation event must link campaign item, snapshot, actor, authority, decision, and timestamp.”
23. “Reconciling residual access after Mover/Leaver should not wait for the next review cycle.”
24. “PAM eligible rights and active privileged sessions are two distinct concepts.”

**Answers:** 1 True; 2 False; 3 True; 4 False; 5 True; 6 False; 7 True; 8 False; 9 True; 10 False; 11 True; 12 True; 13 True; 14 True; 15 True; 16 True; 17 True; 18 False; 19 True; 20 True; 21 True; 22 True; 23 True; 24 True.

## 27. Key Principles to Remember

1. **Attestation is a governance decision on whether existing access should continue**, not an automated grant/remove action.
2. **Reviews must rely on complete, sourced/versioned actual access**, not merely the desired list in IGA.
3. **Reviewers must hold authority and understand privileges/scope**, especially for privileged, export, SoD, multi-tenant, and workload identities.
4. **Keep, Revoke, Modify, Investigate, and No response must be distinct**; silence is not certification.
5. **Immutable snapshots reproduce historical decisions**, yet execution must check latest lifecycle and actual state.
6. **RBAC roles, ABAC scopes, nested groups, direct grants, and app-local ACLs can all create effective access**, requiring inventory coverage management.
7. **IdP/SSO authenticates; SCIM can sync Users/Groups; applications enforce permissions**. No single layer alone guarantees all access remains appropriate.
8. **Mover must proactively remove old access; Leaver must block and revoke immediately per policy**, without waiting for campaigns or being overridden by Keep.
9. **Remediation requires idempotency, version guards, readback, and token/session handling** to prevent residual access or re-grants from stale events.
10. **Multi-source privileges need provenance** so valid rights are not wrongly deleted and scopes broader than policy are not retained.
11. **Non-human identities need dedicated owners and lifecycles**, reviewing entitlements/credentials without assuming employee patterns.
12. **Evidence must bind campaign, snapshot, reviewer authority, decision, target state, and remediation**, protecting integrity and privacy.
13. **Review completion, remediation completion, and effective access verification are distinct metrics**, never merged into one safety claim.
14. **Access recertification complements JML and access requests**, catching privilege creep missed by initial provisioning or change events.

A strong **Attestation program in Access recertification** turns “periodic access checks” into **justified decisions with accountable owners and verified revocation outcomes**. Combined with HRIS, IAM/IGA, IdP, SSO, SCIM, RBAC/ABAC, PAM, service identity governance, and the **Joiner–Mover–Leaver** lifecycle, organizations reduce excess privilege, cut residual access, and maintain trustworthy audit evidence for every entitlement kept, adjusted, or revoked.
