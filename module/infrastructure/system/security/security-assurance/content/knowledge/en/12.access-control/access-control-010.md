# Access review evidence: proving access rights are genuinely reviewed and remediated

## 1. Why must access reviews have evidence?

An application may implement MFA, role-based access control, restricted admin rights, and audit logging, yet still harbor departed staff accounts, permissions left over from department transfers, unrevoked temporary grants, or overly broad service accounts. These rights may have been **validly granted earlier** yet no longer fit current duties and risk levels.

**Access review** is an organized activity verifying **which person or identity holds which rights, on which assets, for which business reason, under whose accountability, and whether those rights remain appropriate**. It is often termed *access recertification* or *user access review* when aimed at re-confirming granted privileges.

**Access review evidence** is the verifiable record proving **user/privilege scope was fully defined, authorized individuals made decisions, inappropriate access was modified or revoked, and post-action live states were verified**. Evidence must also reflect remaining limitations and exceptions; a spreadsheet marked “Reviewed” does not prove access is safe.

In the **Access Control** chapter of **SECURITY_SECURITY_ASSURANCE**, this topic aligns with **evidence-based assessment that systems meet security objectives**. Review outcomes must connect **risk → authorization requirements → security controls → inspection/assessment → evidence → findings → remediation and retesting → residual risk → governance decisions**. This is a recurring assurance activity across development and operations, not an end-of-period sign-off ritual.

### Learning outcomes

After this lesson, learners will be able to:

1. Distinguish **running an access review**, **proving the review occurred**, **proving actual post-action permissions**, and **continuous effectiveness evaluation**.
2. Define scopes accurately across identities, assets, and privileges, including inherited rights, special privileges, service accounts, vendors, and temporary grants.
3. Assemble evidence packages carrying provenance, timestamps, versions, reviewers, decisions, actions, and current-state verification.
4. Evaluate completeness, accuracy, timeliness, trustworthiness, and traceability of evidence.
5. Handle findings, exceptions, and residual risk; prepare auditable records without exposing sensitive information.

## 2. Distinguishing access review from related activities

| Activity | Primary goal | Typical evidence | What cannot yet be concluded |
| --- | --- | --- | --- |
| **Access request/provisioning** | Grant access per approved requests. | Requests, approvals, grant commands, actual granted state. | Whether older grants remain needed. |
| **Joiner–Mover–Leaver (JML)** | Provision, modify, revoke rights along staff lifecycle. | HR events, IAM tickets, entitlement changes. | Whether privileges outside JML were fully inventoried. |
| **Periodic access review** | Re-confirm or require revocation of existing rights. | Permission snapshots, populations, reviewer decisions, remediation, verification. | That the whole org is completely safe or zero wrong access exists out of scope. |
| **Privileged access review** | Inspect high privileges, session grants, break-glass. | Role assignments, PAM/PIM sessions, approvals, expiries, usage, revocations. | That an “inactive” privilege cannot be used via another path. |
| **Access monitoring** | Detect anomalous access or privilege edits in ops. | Audit events, alerts, investigations, responses. | That unused rights are permissible to keep. |
| **Authorization testing** | Prove unauthorized actors are denied at API, DB, storage. | Negative/positive tests by build, environment, and resource. | That all granted rights across all identities have business need. |
| **Audit/assurance assessment** | Evaluate control design and effectiveness against criteria and scope. | Justified conclusions, sample checks, exceptions, findings. | Cannot extrapolate beyond assessed scope or period. |

**Key takeaway:** access review answers **“is this privilege still appropriate?”**; authorization testing answers **“does the system enforce permission decisions properly?”** Both complement each other. A reviewer ordering revocation does not prove the API blocks that access if tokens, caches, database grants, or direct access paths stay active.

### 2.1. Three distinct levels of evidence

| Level | Question to prove | Examples |
| --- | --- | --- |
| **Design evidence** | Do sound review rules and mechanisms exist? | Policy defining scope, cadence, reviewer authority, exception handling. |
| **Execution evidence** | In this period, who/which rights were reviewed and decided? | Complete snapshot, reviewer attestations, timestamps, keep/revoke rationales. |
| **Operating/remediation evidence** | Were decisions deployed and actual post-action permissions verified? | Before/after IAM diffs, effective roles, login/token/session tests as fitting, findings closed post-verification. |

Never substitute level-one evidence for level two or three. **Issued procedures** do not mean **reviewed**, and **signed revocation orders** do not mean **actually revoked**.

## 3. Defining reviewed objects: identity × resource × entitlement

An access review record must distinguish three components:

- **Identity (principal):** human users, service accounts, workloads, bots, admins, vendor accounts, or granted groups.
- **Resource:** applications, APIs, cloud environments, databases, data stores, projects, payrolls, orgs/tenants, export files, logging systems, or secret stores.
- **Entitlement/permission:** roles, groups, read/write/export/approve rights, admin rights, policies, scopes, temporary or conditional grants.

One user can hold multiple entitlements across multiple resources. Sharing a role name like `Admin` across two systems **does not imply identical effect**; know the actual permissions granted and resource scopes.

### 3.1. Identity groups never to overlook

| Group | Examples | Risk if omitted from review |
| --- | --- | --- |
| **Employees** | HR, accounting, ops, support. | Retain rights from old roles; accumulate rights across transfers. |
| **Admins and privileged accounts** | System admins, DBAs, cloud administrators. | Ability to alter data, edit policies, wipe logs, or grant access. |
| **Contractors/vendors** | Consultants, maintenance, integration partners. | Accounts stay live after contracts or tasks end. |
| **Non-human accounts** | Service accounts, workload identities, CI runners, integration bots. | Over-scoped rights, missing sponsors, unrotated secrets. |
| **Break-glass/emergency access** | Emergency accounts, short-term elevated rights. | Temporary rights turn permanent; usage lacks post-review. |
| **Federated identities** | SSO, external IdP, directory groups. | Access revoked at one source yet effective rights remain elsewhere. |
| **Direct or inherited rights** | Direct assignments, groups, nested groups, role bindings. | Reviewers see group names without grasping actual received rights. |
| **Inactive identities/users** | Disabled, dormant, orphaned, ownerless accounts. | Nobody decides; privileges or tokens may remain usable. |

**Service accounts** must also have an appropriate owner or *sponsor* to decide privilege needs. Lacking interactive human logins does not make permissions trivial; accounts can run via jobs, API tokens, or pipelines.

### 3.2. Checking “effective permissions,” not just declared role lists

In practice, permissions can arise from:

1. Direct role assignment to a user.
2. Directory/SSO groups, including nested groups.
3. Attribute-, time-, device-, location-, or environment-based policies (ABAC).
4. Cloud IAM roles, resource policies, service accounts, and role assumption.
5. Database grants, schema/object privileges, and technical accounts.
6. Privileged Identity Management (PIM) or Privileged Access Management (PAM): *eligible* rights and *active* rights.
7. Shared links, long-lived tokens, API keys, or unrevoked sessions.
8. Admin rights within tenants, projects, repositories, and sub-systems with independent authorization.

Reviewers must see the **business meaning of entitlements**, especially inherited rights. Handing an approver only the group name `HR_GLOBAL_READERS` without explaining which tenants’ data it reads turns “Keep” decisions into guesswork.

### 3.3. Data scope and tenant boundaries

In multi-tenant SaaS, “Read Employee” needs **tenant/resource scope**; permission to read tenant A records does not grant tenant B. If access reviews snapshot only roles without tenants, cross-tenant risks vanish from view.

For cloud or database systems, reveal **grant paths and inheritance**. Reviewers need not read lengthy JSON policies verbatim, yet reports should translate rights intelligibly while allowing technical drill-downs when questioned.

## 4. Setting access review objectives, cadences, and triggers

### 4.1. Policies and applicable criteria

An access review policy should specify:

| Policy field | What to clarify |
| --- | --- |
| **Scope** | Systems, environments, data, principal types, entitlements, and special rights. |
| **Frequency** | Risk-based cadence; period end dates, snapshot timing, and completion deadlines. |
| **Out-of-cycle triggers** | Role transfers, offboarding, detected abuse, incidents, IAM/role or vendor edits. |
| **Reviewer authority** | Who understands business need and holds keep/revoke decision authority? |
| **Decision vocabulary** | Keep, Revoke, Modify, Investigate, Exception, Not applicable (with rationale). |
| **Response deadline** | When inappropriate rights must be fixed; risk-based prioritization. |
| **Escalation** | Absent reviewers, disagreements, above-threshold special rights, or missing evidence. |
| **Verification criteria** | Evidence of implemented changes and live access-state confirmation. |
| **Evidence protection/retention** | Read access, data sources, history, format, retention period per relevant policy. |

No single cadence applies universally to every system. Organizations may review **privileged access and sensitive data systems more frequently** than low-risk rights, per applicable policies/contracts/obligations. Never present “quarterly” as a universal rule.

### 4.2. Periodic reviews do not replace immediate action

Departing users must follow **JML/leaver controls**, never waiting for the next scheduled review. Upon detecting leaked tokens or exploited admin rights, follow incident response and escalate to proper authority. Periodic reviews catch missed drifts and re-confirm fitness; **they never excuse delaying urgent containment**.

### 4.3. Scaling review depth by risk

| Situation | Review depth to consider | Reason |
| --- | --- | --- |
| Accounts able to alter payout amounts, beneficiaries, or grant rights. | Inspect each entitlement, context, SoD, grant history, and expiry. | Integrity and fraud consequences can be severe. |
| Service accounts reading multiple tenants. | Confirm owners, workloads, secrets, API scopes, and role-assumption paths. | Machine rights have low visibility and huge blast radius. |
| Sensitive data view rights in one tenant. | Verify business role and tenant/resource scope. | Prevents privilege creep and cross-tenant exposure. |
| Low-risk public content viewing. | Can apply streamlined policy workflows. | Reduces reviewer fatigue while keeping clear scope. |
| Temporary/break-glass rights. | Inspect activation sessions, approvers, expiries, and post-reviews. | Special rights must not harden into standing access. |

## 5. Attributes making access review evidence credible

### 5.1. Completeness – full in-scope coverage

A sample signed 100% by reviewers is worthless if it drops all service accounts or inherited group rights. **Completeness** answers: *was the full population needing review identified?*

Check by reconciling principal and entitlement lists from **authoritative sources**—e.g., HRIS for staff, vendor rosters for suppliers, IdP/directory for identities, IAM/PAM and app/database/cloud for actual rights. Check HR-less accounts, aliases, internal transfers, nested groups, temporary rights, and resources outside central provisioning.

### 5.2. Accuracy – right permissions and state

An entitlement snapshot must capture **effective permissions at assessment time**. A “role matrix” doc may differ from live production. Systems drift, users receive direct off-group grants, roles change semantics, or stale tokens retain rights.

Spot-check samples against live app/IAM/DB configs; when review feeds aggregate data, document transformation logic into intelligible entitlements and inspect source paths.

### 5.3. Timeliness – right period, right point in time

Access can shift between **extraction**, **review**, and **remediation**. Evidence packages therefore need:

- `snapshot_at`: data capture timestamp.
- `review_opened_at`, `review_closed_at`: reviewer inspection/decision window.
- `decision_at`: per-entitlement decision timestamp.
- `change_applied_at`, `verified_at`: privilege change and verification timestamps.
- Timeframe covered and how **mid-review changes** are handled.

Last month’s list may already be stale after staff transfers or role definition edits. Re-sync new/modified rights in period, or run event-triggered supplemental reviews.

### 5.4. Fitting authenticity, integrity, and non-repudiation

Auditors need to know **who exported data, who reviewed, who approved, and whether records could be silently altered**. Store authenticated reviewer identities, timestamps, audit trails, and version history. Use immutable snapshots by design or equivalent tamper controls.

**File hashes** detect altered bytes **after hash generation**, yet **do not prove** source accuracy or exporter identity. Combine with provenance, access controls, collection logs, and repository governance.

### 5.5. Traceability and reproducibility

Every decision must trace **identity → entitlement → resource/tenant → reviewer → rationale → action → final state → evidence**. When auditors pick any row, owners must reconstruct why access stayed or left, plus proof the decision took effect.

### 5.6. Confidentiality of the evidence itself

Review artifacts can expose admins, permission architectures, sensitive apps, HR data, and unpatched weaknesses. Never copy tokens, passwords, or real salary figures into spreadsheets or tickets. Store only **minimal identifiers and pointers into protected repositories**, restricting read access to performers, assessors, and auditors.

## 6. Access review workflow across the evidence lifecycle

```mermaid
flowchart TD
    A["Finalize policy, period, owners, scope, population"] --> B["Extract effective rights; save sourced snapshot"]
    B --> C["Reconcile HR/IdP/app/IAM/PAM; detect missing rights"]
    C --> D["Normalize entitlements, tenants, risk; assign reviewers"]
    D --> E["Reviewers decide Keep / Revoke / Modify / Investigate"]
    E --> F{"Needs change or unclear?"}
    F -->|"Yes"| G["Log finding/action, owner, due date, exposure reduction"]
    F -->|"No"| H["Record attestation and keep rationale"]
    G --> I["IAM/App owner executes revocation or adjustment"]
    I --> J["Read live permissions, run fitting tests, log verification"]
    J --> K{"Meets criteria?"}
    K -->|"No"| G
    K -- "Yes" --> L["Close action with evidence; update residual risk"]
    H --> M["Reconcile new grants and assess completeness"]
    L --> M
    M --> N["Close review, exceptions, report, archive records"]
    N --> O["Continuous monitoring, triggers, next cycle"]
```

### Step 1 — Initialize review campaign

Specify `review_id`, period, data point-in-time, asset sources, identity types, in-scope entitlements, authorized reviewers, and closure rules. Define when **new or changed rights during the period** must be reconciled or supplementally reviewed.

Never define success merely as “100% rows ticked”: include **coverage, valid decisions, and remediation of inappropriate access**.

### Step 2 — Collect source evidence

Pull data from apps, IdP/directory, cloud IAM, PAM/PIM, databases, and business sources. Record **source/tool, extraction privileges, query filters, timestamps, asset scope, record counts**, and snapshot IDs. Raw evidence should be reconcilable during audits.

If an app exports only active users, check whether **disabled accounts still holding tokens/grants**, guests, services, groups, or non-SSO accounts were dropped.

### Step 3 — Verify completeness and normalize

Reconcile identities against staff/vendor rosters, resource inventories against live systems, and direct/inherited entitlements. Normalize into records with stable IDs, role meanings, tenant/resource scopes, sources, and states.

**Ownerless** items must never be silently dropped; route them to `investigate` or findings with assigned accountability.

### Step 4 — Route to the right reviewers

Reviewers must understand **business need and privilege sensitivity**, holding keep/revoke authority in their assigned scope. Line managers know job duties yet may not grasp `cloud:iam:*`; supply entitlement descriptions and involve app owners/security for technical or high privileges.

Never let reviewed individuals **self-approve their own special access** when controls require independence. On conflicts, escalate or assign alternate reviewers per policy.

### Step 5 — Record justified decisions

Common decisions:

| Decision | Meaning | Data to preserve |
| --- | --- | --- |
| **Keep/Approve** | Access remains needed within permitted scope. | Reviewer, date, rationale/context, tenant and scope, expiry if any. |
| **Revoke** | Need ended or unauthorized; must remove. | Reason, priority, action owner, deadline, closure criteria. |
| **Modify** | Must narrow/switch role/scope or make temporary. | Target state, change request, deadline, post-change testing. |
| **Investigate** | Missing owner, unclear role meaning, disagreement, or uncertain data. | Clarification questions, handler, deadline, interim exposure reduction if needed. |
| **Exception per policy** | Fails standard rules yet has valid review mechanism. | Risk owner/approver, scope, compensating controls, expiry, triggers. |
| **Justified Not applicable** | Row/asset out of approved scope, not due to missing data. | Rationale, evidence, and scope confirmer. |

**Reviewers must not retain sensitive access with a contextless “OK.”** Rationales can be brief yet verifiable—e.g., “Responsible for tenant A payroll reconciliation through handoff; needs view only, not account-edit rights.”

### Step 6 — Execute decisions and verify

Privileges removed in a directory **may persist** in apps using local accounts, cloud roles, API tokens, or active sessions. You must:

1. Identify real grant sources: direct, group, nested group, role binding, token, resource policy.
2. Modify/revoke in the right place with authorized rights.
3. Verify **post-change effective entitlements**.
4. Check sessions, tokens, cached permissions, alternate paths, and rights arising from remaining groups.
5. Where risk warrants, run **negative authorization tests** using test principals or controlled checks.
6. Archive actions/tickets, before–after diffs, timestamps, verifiers, and limitations.

A finding **never closes** merely because a ticket says `Done` or an admin emailed “access deleted.” Require post-action permission evidence across relevant scope.

### Step 7 — Finalize completeness and evidence-based reporting

Post-review, inspect mid-campaign changes, new accounts, temporary grants, pending decisions, and overdue remediations. Reconcile supplemental snapshots or deltas per agreed review rules. Reports must disclose **reviewed sets, uncovered gaps, exceptions, and unremediated access**—never just overall tick percentages.

## 7. Minimum required evidence set

An access review can store these items across systems, provided **references stay stable and auditable**:

| Evidence ID/type | Mandatory info | Question it answers |
| --- | --- | --- |
| **EV-SCOPE: scope & policy** | Review ID, policy version, systems/tenants, population, period, thresholds, exclusions. | What was assessed, against which criteria? |
| **EV-SOURCE: source inventory** | HR/IdP/app/IAM/PAM sources, extracted objects, queries or API scopes, timestamps. | Where did the dataset originate? |
| **EV-SNAPSHOT: entitlement export** | Identity/resource/permission, direct/inherited path, state, capture timestamp. | Who held what at extraction time? |
| **EV-RECON: completeness check** | Counts per source, missing/extra records, reconciliation logic, handling outcomes. | Were significant accounts or rights missed? |
| **EV-ATTEST: reviewer decisions** | Reviewer ID, authority, per-entitlement decision, rationale, date, list version. | Who reviewed and what did they decide? |
| **EV-EXCEPTION: approved deviation** | Scope, risk, approval tier, conditions, expiry, compensating controls. | Is out-of-policy retention authorized? |
| **EV-ACTION: remediation** | Tickets, owners, due dates, requested and executed edits. | Who is fixing what? |
| **EV-VERIFY: effective-state evidence** | Before/after permission states, tests, assets, timestamps, verifiers. | Did revocation/narrowing take real effect? |
| **EV-CLOSE: campaign closeout** | Final scope, coverage, exceptions, overdue actions, governance decisions. | With what residual risks did the campaign conclude? |

**A single screenshot cannot replace the full package.** It may omit filters, off-screen rows, timestamps, inherited rights, and before/after comparison. If screenshots are used because tools lack exports, add context, total population, integrity controls, and proper sampling rules.

## 8. End-to-end practical example: access review of a multi-tenant HR SaaS

**Hypothetical context:** an HR platform serves multiple customers. It has tenants A and B, an HR app, payroll-export API, database, cloud object storage, and reporting service. Each tenant has HR admins, profile viewers, payroll teams, and integration accounts. Some accounts use SSO; several technical accounts have independent grants.

Assurance defines key risks:

| Risk ID | Scenario | Review objective/criteria |
| --- | --- | --- |
| **R-01** | Cross-tenant read/export rights → profile leaks. | Confidentiality: entitlements and tenant scopes need approved rationale. |
| **R-02** | Bank-account edit rights linger with transferred staff. | Integrity: only fitting duties/roles may edit and approve. |
| **R-03** | Contractor or former employee accounts still access system. | Confidentiality/traceability: lifecycle and rights revoked promptly. |
| **R-04** | Service account reads all tenants with live credentials. | Confidentiality: workload-minimal rights, owner, secret lifecycle. |
| **R-05** | Emergency and admin accounts keep out-of-purpose access. | Confidentiality/integrity: special rights need approval, expiry, post-review. |

### 8.1. Sample population before review

All names/IDs below are **mock data**. Suppose this cycle has **8 entitlement records** in the review set after source reconciliation. Each row represents one principal’s entitlement, not one unique person.

| Row ID | Principal | Resource and effective rights at snapshot | Grant source | Business facts |
| --- | --- | --- | --- | --- |
| **AR-01** | `usr-hr-a` | Tenant A / view profiles | Group HR-A via SSO. | Active HR staff at tenant A. |
| **AR-02** | `usr-pay-a` | Tenant A / approve salary bank edits | Direct role assignment. | Moved to reconciliation-only role; no longer approves. |
| **AR-03** | `usr-support` | Tenants A and B / read sensitive profiles | System-wide support group. | Support needs ticket-specific access, not standing reads. |
| **AR-04** | `ext-contractor-9` | Tenant B / export profiles | Local app account. | Contractor agreement ended. |
| **AR-05** | `svc-report-job` | All tenants / read and export CSV | Cloud service role + DB grant. | Job builds tenant A reports only. |
| **AR-06** | `admin-breakglass` | System-wide / privileged admin | PAM/PIM emergency role. | Unclear if any overtime activations occurred. |
| **AR-07** | `usr-hr-b` | Tenant B / view profiles | Nested group HR-B/Readers. | Active HR with confirmed need. |
| **AR-08** | `svc-audit-pipe` | Log service / emit audit events | Workload identity. | Needs event write only, not audit read/delete. |

**Completeness assumption:** eight rows are a **lesson test set**, not a full real system’s entitlements. To conclude “8/8 reviewed,” first prove related sources were reconciled and no in-scope principals/entitlements were left outside the table.

### 8.2. Reviewer decisions

| Row | Decision | Recorded rationale | Accountable reviewer |
| --- | --- | --- | --- |
| **AR-01** | **Keep** | Tenant-A-only view matches HR duties. | Tenant A HR owner. |
| **AR-02** | **Revoke** | User transferred duties; approval right no longer valid. | Payment process owner. |
| **AR-03** | **Modify** | Replace standing cross-tenant access with approved ticket- and time-bound support access. | Customer data product/risk owner. |
| **AR-04** | **Revoke – priority per leaver policy** | Contract ended; inspect all remaining access paths. | App owner + vendor sponsor. |
| **AR-05** | **Modify** | Shrink cross-tenant rights to workload-required tenant A scope. | Integration owner and cloud/platform owner. |
| **AR-06** | **Investigate** | Inspect activation criteria, live sessions, independent reviewer, emergency expiry. | Privileged access owner/security. |
| **AR-07** | **Keep** | Tenant B view matches duty; inherited right confirmed. | Tenant B HR owner. |
| **AR-08** | **Modify** | Narrow log-writer role, stripping unneeded read/delete if present. | Security logging owner. |

For AR-06, **Investigate is not Keep**. If exposure is high-risk, consider interim limits and escalate during inquiry; never let special privileges sit indefinitely due to unknown ownership.

### 8.3. Post-action evidence for modified rows

| Row | Action | Required evidence to verify closure |
| --- | --- | --- |
| AR-02 | Strip direct approval role; check equivalent rights from other groups. | Before–after IAM/app roles; test showing user cannot approve transactions; privilege-edit audits. |
| AR-03 | Remove global role; provision approved ticket/tenant/time-bound support mechanism. | New effective scope, approved access sessions, negative test denying tenant B without ticket. |
| AR-04 | Disable/remove local identity; revoke tokens and in-scope login paths. | User state, token/session revocation where applicable, SSO/local reconciliation, controlled negative access tests. |
| AR-05 | Narrow cloud IAM + DB grants for job; check dependencies. | Effective policies and DB grants; test job reads tenant A data only. |
| AR-06 | Review PAM/PIM activity, standing rights, activation sessions, approvals. | Activation logs, role eligibility, expiries, authorized reviewer decisions. |
| AR-08 | Restrict workload identity to scoped event append/write operations. | Effective service role, negative log read/delete tests, deploy ID. |

Suppose post-decision, only AR-02, AR-04, and AR-05 are **implemented and retested passing**; AR-03 and AR-08 lack sufficient evidence and AR-06 remains under investigation. You **must not report “8/8 access review completed with all deviations remediated.”** You may report “8/8 rows have initial decisions; 3/5 change rows verified; 1 under investigation; remainder lack closure evidence,” with clear grouping definitions. If AR-06 lacks a **final decision**, exclude it from final-decision ratios as well.

### 8.4. Core issue of post-revocation evidence

If a reviewer marks Revoke for AR-04 and a ticket closes yet **the local account keeps an unexpired API token**, the decision has not achieved intended effect. Evaluate **actual grant paths**, not merely statuses in campaign tools.

Conversely, if AR-05 is narrowed in cloud IAM yet DB grants still read all tenants, remediation is **insufficient**, because effective entitlements persist on another data path.

## 9. Auditable access review record template

Below is an **illustrative YAML review record template**, not an official IAM/GRC product schema or executable config. IDs, dates, principals, and roles are sample data; use pseudonyms instead of real PII.

```yaml
review_id: "AR-HR-2026-Q4-01"
title: "HR SaaS application access review"
service: "HR SaaS multi-tenant"
period: "2026-Q4"
policy_ref: "POL-ACCESS-REVIEW-v2"
scope:
  environment: "production"
  tenants: ["tenant-A", "tenant-B"]
  resources: ["HR application", "CSV export", "Database", "Cloud IAM", "PAM"]
  principal_types: ["human", "external", "service", "privileged"]
  entitlement_types: ["direct", "inherited", "eligible", "temporary"]
  snapshot_at: "2026-11-28T09:00:00+07:00"
  exclusions: []
source_evidence:
  - ref: "EV-IDP-01"
    source: "Identity provider user and group export"
    extracted_at: "2026-11-28T09:00:00+07:00"
  - ref: "EV-IAM-02"
    source: "Runtime application, DB and cloud grants"
    extracted_at: "2026-11-28T09:05:00+07:00"
population_reconciliation:
  evidence_ref: "EV-RECON-03"
  scope_population_rows: 8
  unexplained_gaps: 0
  reconciliation_method: "Compare IdP/HR/vendor roster with app and IAM"
entries:
  - entry_id: "AR-01"
    principal_id: "usr-hr-a"
    resource: "tenant-A employee records"
    entitlement: "read"
    grant_path: "SSO group HR-A"
    reviewer_role: "Tenant-A HR owner"
    decision: "keep"
    rationale: "Current HR duties"
    decided_at: "2026-11-28T10:00:00+07:00"
    decision_evidence_ref: "EV-ATTEST-01"
  - entry_id: "AR-02"
    principal_id: "usr-pay-a"
    resource: "tenant-A payment beneficiary"
    entitlement: "approve_change"
    grant_path: "direct"
    reviewer_role: "Payment process owner"
    decision: "revoke"
    rationale: "Transferred to reconciliation duties"
    decided_at: "2026-11-28T10:10:00+07:00"
    decision_evidence_ref: "EV-ATTEST-02"
    remediation:
      action_id: "ACT-AR-02"
      action_owner_role: "Application IAM owner"
      status: "verified_closed"
      effective_state_evidence_ref: "EV-ROLE-AFTER-02"
      negative_test_ref: "TEST-APPROVE-DENIED-02"
      verified_at: "2026-11-28T14:00:00+07:00"
  - entry_id: "AR-06"
    principal_id: "admin-breakglass"
    resource: "production administration"
    entitlement: "emergency_admin"
    grant_path: "PAM eligible and activatable"
    reviewer_role: "Privileged access owner"
    decision: "investigate"
    rationale: "Insufficient activation and approval history"
    decided_at: "2026-11-28T10:30:00+07:00"
    action_ref: "ACT-PAM-VERIFY-06"
    due_date: "Per approved risk handling deadline"
    final_decision: "pending"
closeout:
  campaign_status: "open_pending_followup"
  evidence_manifest_ref: "EV-MANIFEST-01"
  unresolved_action_refs: ["ACT-PAM-VERIFY-06"]
  risk_register_refs: ["R-02", "R-03", "R-05"]
  next_review: "Per approved schedule and triggers"
```

**Do not confuse the 3-entry sample with the exercise’s 8-entry population:** the YAML intentionally quotes **three representative decisions**, not a full export. Real records must preserve all **eight records** in `EV-SNAPSHOT`/`EV-ATTEST` with complete trails. Campaign coverage can only be concluded when original files are archived and reconciled; an abbreviated example proves nothing about completeness.

### 9.1. Extra fields in real implementations

Store **actual person/team IDs of reviewers**, proof of their policy authority, role definition versions, exact systems and tenants, approval chains, actionable deadlines, `effective_state_before`/`effective_state_after` columns, session/token check results, mid-period changes, and finding open/close histories.

For multi-year retention mandates, follow **active organizational retention policies** rather than picking arbitrary intervals. Consider personal data rules, auditor access restrictions, and purge controls upon retention expiry.

## 10. Techniques for verifying completeness and consistency

### 10.1. Reconciling relatively independent sources

One structure:

1. **HRIS/vendor roster:** who holds active employment/contracts, business roles, and start/end dates?
2. **IdP/directory:** who holds identities, groups, guest/external accounts, disabled accounts?
3. **Application/IAM/DB/PAM:** who **actually holds** roles/permissions, including direct and inherited grants?
4. **Asset inventory:** which apps/tenants/services must appear in the review set?
5. **Audit/configuration records:** were emergency grants or accounts created outside central provisioning?

Reconciliation must be **bidirectional**. Filtering IdP lists into apps misses app-local accounts. Reconciling app lists against HR misses service accounts lacking employee records; service accounts need dedicated sponsors/owners.

### 10.2. Population reconciliation pseudocode

Below is **algorithmic pseudocode**, not a production script. Data is read in authorized environments without automatically exposing sensitive identities:

```text
roster = loadApprovedHumanAndVendorRoster()
identities = loadAllIdentityProviderAccounts()
entitlements = loadEffectiveAppDbCloudPamGrants()
serviceOwners = loadServiceAccountSponsors()
resources = loadInScopeResourceInventory()

for resource in resources:
    assert exportSourceAndTimestampRecorded(resource)

for grant in entitlements:
    principal = resolveStablePrincipalId(grant, identities)

    if principal is unknown:
        createFinding("unknown_principal_with_entitlement", grant)

    if grant.isHuman and not roster.contains(principal):
        createFinding("orphan_or_leaver_access", grant)

    if grant.isService and not serviceOwners.contains(principal):
        createFinding("unowned_service_entitlement", grant)

    if not resources.contains(grant.resourceId):
        createFinding("out_of_inventory_resource", grant)

    normalizeAndRecord(
        principalId = principal,
        resourceId = grant.resourceId,
        tenantScope = grant.tenantScope,
        effectivePermission = grant.effectivePermission,
        grantPath = grant.directOrInheritedPath,
        sourceRef = grant.sourceRef
    )

reconcileRowCountsAndExceptionsBySource()
publishScopeAndEvidenceManifest()
```

**Crucial condition:** the algorithm is complete only **across inventoried and accessible sources**. If an app lacks an effective-permission API or PAM exports omit eligible grants, document limitations and remediation plans rather than claiming absolute completeness.

### 10.3. Reconciling by count and by attributes

Do not compare only “matching row counts.” Two sources can show 100 rows while holding different people/rights. Reconcile by **principal ID, resource ID, entitlement ID, grant path, and tenant scope**, checking ownerless rights and missing role descriptions too.

When full comparison is unfeasible, apply justified sampling and report **sample scope**—e.g., checking a subset of direct privileges and inherited groups; sample results do not prove 100% accuracy outside the sample.

## 11. Access reviews for privileged access, service accounts, and temporary grants

### 11.1. Privileged access (PAM/PIM)

Admin reviews should never ask only “does this user have the Admin role?”. Examine:

- **Eligible vs. active:** who can activate privileges, who actually activated them, and under what conditions.
- **Duration and approval:** do special rights require dual approval, tickets, and rationales?
- **Break-glass:** do emergency accounts have sponsors, secret custody, logged usage, and post-reviews?
- **Privilege scope:** can they grant other rights, delete audits, access backups/keys, or cross tenants?
- **Separation of duties:** conflicts with transaction create/approve or development/release gates?
- **Usage/change evidence:** activation logs, requests, role assignments, and post-expiry states.

**Never treat “no admin session in logs” as “no privilege exists.”** Eligible access can be activated later, and logs may lack scope or timeframe coverage.

### 11.2. Service accounts and workload identities

For technical accounts, reviewers are typically **application owners/workload sponsors**, not line managers. Records require:

| Field | Question |
| --- | --- |
| Workload and owner | Which job/service uses the identity? Who is accountable? |
| Effective rights | Which data can it read/write; cross-tenant, storage, secret manager, or deploy rights? |
| Grant paths | Direct roles, cloud role assumptions, DB grants, API scopes, or nested groups? |
| Credential lifecycle | How are secrets/keys/tokens issued and revoked? Are excess credentials present? |
| Usage evidence | Is there proof the workload needs those rights, or merely legacy grants? |
| Segregation | Is the identity shared across dev/test/prod or multiple services? |
| Decision + verification | If narrowed, do job functional tests and negative access tests pass? |

Broad rights combined with “the job runs fine” do not prove all those rights are needed. Pair **duty-scoped permissions, behavioral testing, and change monitoring**; never strip rights recklessly causing outages without verification/rollback plans.

### 11.3. Session- or time-bound privileges

JIT/temporary privileges require visibility into:

- Who **can** activate rights, under what conditions, and who approves.
- Who **did** activate rights in period, when, for how long, and why.
- Whether rights auto-expire or persist via tokens/sessions/caches.
- Whether anomalous sessions are audited and independently reviewed.

Never merge “eligible” and “active” into one unexplained cell; the two states raise distinct risk questions.

## 12. Distinguishing review decisions from remediation verification

### 12.1. Post-change readback techniques

A reviewer chooses **Revoke** for user X’s entitlement. An effective workflow must answer:

1. **Which sources granted access?** Direct assignment, group, nested group, local account, database grant, PAM role, token?
2. **Which sources were edited?** Removing the user from one group while a direct grant stays leaves access intact.
3. **What is post-change effective access?** Re-read runtime roles/grants from authoritative systems.
4. **Are sessions and tokens still valid?** Must tokens be revoked or wait out TTL per approved policy? If access remains possible, full revocation cannot be claimed.
5. **Are other paths equivalent?** APIs, file links, DBs, cloud roles, and integrations.
6. **Who verifies?** Someone separate from the implementer where risk or policy requires, with evidence refs.

For sensitive privileges, use test principals or controlled checks to confirm **denial behavior**. Avoid asking revoked users to attempt accessing sensitive unauthorized data or disrupting production.

### 12.2. Statuses never to confuse

| Status | Available evidence | Fitting conclusion |
| --- | --- | --- |
| **Reviewer approved revoke** | Decision with reviewer and timestamp. | Revocation requested; cannot claim executed. |
| **Ticket completed** | Ticket logs implementation and config edits. | Processing trail exists; needs runtime check. |
| **Source updated** | IdP/group removed grant. | That source stopped granting; check app-local/tokens/other paths. |
| **Effective state verified** | Current permissions and related paths pass checks. | Basis exists for revocation in verified scope/time. |
| **Risk reassessed** | Owner inspected findings, tests, remaining impact. | Current risk conclusion and authorized decision exist. |
| **Unknown/partial** | A path went unchecked or info is missing. | Do not mark verified closed; assign action. |

### 12.3. Example of a fixed yet unclosable finding

A transferred user lost their bank-account edit role in IAM, yet an old API key bound to a local admin account still works. Evidence of **IAM role revocation** is real, yet the **control objective** “this person cannot alter beneficiary accounts” remains unproven. Continue investigating, revoke or scope the API key, and retest in scope.

## 13. Evidence manifests, storage, and auditability

### 13.1. What is an evidence manifest?

An **evidence manifest** catalogs and links evidence artifacts into a traceable package instead of scattered screenshots over email. Each entry needs:

- Evidence ID, type, and related objectives/risks/controls.
- Assets, tenants/data groups, period, and timeframe.
- Source systems, extraction methods, executors, and timestamps.
- Snapshot/version IDs and protected repository locations.
- Completeness/quality check results, limitations, and exception refs.
- Update history, access permissions, retention rules, and evidence expiry.

### 13.2. Condensed manifest template

```yaml
manifest_id: "EV-MANIFEST-AR-2026-Q4"
review_id: "AR-HR-2026-Q4-01"
classification: "restricted"
scope_ref: "EV-SCOPE-01"
artifacts:
  - evidence_id: "EV-SNAPSHOT-01"
    type: "effective_entitlement_snapshot"
    source: "Application and IAM export"
    captured_at: "2026-11-28T09:00:00+07:00"
    population_ref: "POP-HR-01"
    storage_ref: "protected-evidence-store:EV-SNAPSHOT-01"
    limitations: ["Must reconcile local rights against IdP"]
  - evidence_id: "EV-ATTEST-01"
    type: "review_decisions"
    source: "Access review campaign"
    captured_at: "2026-11-28T11:00:00+07:00"
    storage_ref: "protected-evidence-store:EV-ATTEST-01"
    reviewer_identity_verified: true
  - evidence_id: "EV-VERIFY-02"
    type: "post_revocation_verification"
    source: "Runtime IAM and application access check"
    captured_at: "2026-11-28T14:00:00+07:00"
    storage_ref: "protected-evidence-store:EV-VERIFY-02"
    related_action: "ACT-AR-02"
quality_checks:
  source_scope_recorded: true
  entitlement_population_reconciled: true
  reviewer_attribution_preserved: true
  unresolved_exceptions_reported: true
retention: "Per applicable policy and obligations"
access_control: "Restricted to authorized review/audit group"
```

Paths like `protected-evidence-store:...` are **sample identifiers**, not real URLs or live data. Manifests verify package completeness; **they do not prove artifact contents are accurate** without reconciling source systems.

### 13.3. Preserving provenance and preventing silent tampering

Reliable evidence storage typically features:

1. Repositories with read/write access control, access logs, and versioning.
2. Reproducible extraction methods or API scopes, timestamps, and collectors.
3. Reviewer records bound to verified identities, not typed text boxes.
4. Edit histories for decisions or entitlements without silently overwriting originals.
5. Integrity checks where appropriate—e.g., content hashes/IDs and anti-tamper policies.
6. Retention bounds and proper disposal mechanisms upon expiry.

Not every organization needs an expensive GRC suite or digital signatures on every cell. Storage can be simple, yet must provide **adequate authenticity, integrity, traceability, and confidentiality** proportional to risk.

## 14. Accountability: who reviews, fixes, and decides risk?

In access reviews, **business-need confirmers**, **identity/access managers**, **assurance assessors**, and **risk acceptors** may be distinct people. The RACI table below is **illustrative**, not overriding organizational hierarchies:

| Activity | Product/Risk owner (PO) | Application owner (APP) | IAM/Platform (IAM) | HR/Vendor sponsor (HR) | Security/GRC (SEC) | QA/Assessor (QA) | Leadership (LD) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Define policy, scope, schedule, criteria | C | C | C | C | **A/R** | C | I |
| Inventory resources and live entitlements | C | **A** | **R** | C | C | C | I |
| Provide HR/vendor status | I | C | C | **A/R** | C | I | I |
| Reconcile completeness and distribute population | C | **R** | R | C | **A** | R | I |
| Decide keep/revoke business access | **A** | **R** | C | C | C | C | I |
| Review/decide privileged technical rights per tier | **A** | **R** | R | C | C | C | I |
| Execute revoke/modify in IdP, app, cloud, DB | I | R | **A/R** | C | C | C | I |
| Verify revocation effect and evidence | I | C | R | I | C | **A/R** | I |
| Compile findings and assurance conclusions | C | R | R | C | **A** | **R** | I |
| Accept residual risk within delegated authority | **A** | C | C | C | **R** | C | I |
| Decide risk exceeding PO authority | **R** | C | C | C | **R** | C | **A** |
| Review program effectiveness and resourcing | R | C | C | C | **R** | C | **A** |

**R = Responsible**, **A = Accountable**, **C = Consulted**, **I = Informed**; `A/R` means one role executes and holds final accountability for that activity. Each row has one `A` in this example split. Real organizations may separate **business access decisions** from **platform admin privileges** into distinct flows with specialized reviewers and anti-self-approval rules.

### 14.1. Reviewers must hold authority and context

Line managers confirm whether staff need system access; application owners know what roles allow; risk owners judge exception impacts. If someone lacks needed context, **consult or reassign reviewers** instead of habitually rubber-stamping.

### 14.2. Independence

Holders of privileged entitlements should not be the sole certifiers of their own access when policy requires independent evaluation. Small teams can use cross-checks, higher-tier reviews, and traceable evidence—never assuming a tick mark equals valid approval.

## 15. Findings, exceptions, and risk acceptance decisions

### 15.1. Typical access review findings

| Finding | Cause/impact | Appropriate action |
| --- | --- | --- |
| Leaver retains active local account. | JML or SSO deprovisioning missed the app. | Revoke paths, reconcile similar accounts, retest. |
| Transferred staff keeps payment approval right. | Privilege creep, failed duty segregation. | Strip role, check SoD and inherited grants. |
| Support team holds global read across tenants. | Over-scoped privileges, huge blast radius. | Design JIT/ticket-based scope, run negative tests. |
| Ownerless or overly broad service account. | Nobody evaluates need; high secret exposure. | Assign sponsor, narrow rights, verify workload and secret lifecycle. |
| Reviewer misses privileged review deadline. | Missing decisions, evidence, accountability. | Escalate, reduce exposure if needed, finish justified review. |
| Role revoked in IdP yet persists via local/token. | Desynchronized enforcement controls. | Find remaining grant paths, revoke, test effective state. |

### 15.2. Access exceptions differ from standard Keep decisions

**Keep** concludes access fits applied criteria. **Exception** covers access breaking normal rules yet processed via a **valid exception mechanism**. Exceptions must record:

- Entitlement, tenant/resource scope, and business justification.
- Risk scenario, impact, likelihood, and evidence-backed residual risk.
- Verifiable exposure-reduction measures.
- Hierarchical approver, date, duration, auto-expiry/revocation conditions.
- Tracker, triggers, and reassessment requirements.

Never use exceptions to legitimize violating laws, contracts, or non-waivable mandates. If access is too dangerous or lacks approval authority, **escalate, restrict, or stop the access** per procedure.

### 15.3. Risk registers and post-review conclusions

Access review outcomes must update related risk scenarios while separating:

- **Inherent risk:** assumed risk before controls.
- **Current residual risk:** remaining risk today given controls with proven fitness.
- **Target residual risk:** expected risk post-revocation/adjustment before completion or verification.

If a reviewer selects Revoke today yet IAM has not executed it, **current residual risk does not drop automatically**. If a role was stripped yet tokens stay live, assess the remaining path. Only when effective permission states are verified can assessors update current residual risk **within evidenced scope**—never declaring zero risk.

## 16. Metrics measuring access review quality

Metrics must include **denominators, timestamps, scopes, data sources, and exception handling**. Never use pretty percentages to hide missing entitlements.

| KPI/KRI | Formula or breakdown | Interpretation limits |
| --- | --- | --- |
| **Population coverage** | In-scope entitlements entered into review / total reconciled in-scope entitlements. | Incomplete if assets or grant sources went uninventoried. |
| **Final decision completion** | Rows with valid authorized decisions / total rows needing decisions. | Open Investigate items never count as Keep. |
| **On-time reviewer completion** | Valid decisions finished on time / total due decisions. | Fast bulk clicks prove zero quality. |
| **Remediation verification coverage** | Revoke/Modify actions with verified evidence / total Revoke/Modify actions needing proof. | Ticket Done does not equal access removed. |
| **Overdue high-risk access** | High-risk access needing fixes overdue without verification, aged by owner. | Prioritize by impact, not row counts. |
| **Orphan/unowned identities** | Granted principals lacking valid sponsors/owners / total in-scope granted principals. | Service accounts miss HRIS yet still need owners. |
| **Exception aging** | Overdue/unreassessed exceptions / total in-scope exceptions. | Never auto-renew. |
| **Review evidence validity** | Rows/evidence matching right env, time, source, role version / sample tested. | Screenshots lacking metadata lack provenance. |
| **Post-revocation test failures** | Cases where tests confirm access lingered post-claimed revocation. | Inspect root causes and missed paths. |
| **Recurrence of excess access** | Recurring excess-access findings post-fix, by grant source and root cause. | Rising counts may reflect better discovery, not worsening controls. |

### 16.1. Honest reporting example

Suppose a period has 100 confirmed in-scope entitlements:

- 96 hold valid reviewer decisions; 4 remain in Investigate.
- Out of 20 needing Revoke/Modify, 12 are verified fixed; 8 remain in progress.
- 3 service accounts lack confirmed sponsors, 1 holding multi-tenant read rights.

Do not write **“96% compliant.”** Write more accurately: **“96/100 rows have final decisions; 12/20 edits verified; 8 actions unverified, 4 decisions under investigation, and 3 service accounts awaiting owner confirmation; cross-tenant privilege risk prioritized.”** Leadership decisions require **quality and impact of unmet items**.

### 16.2. Sampling for evidence inspection

Assessors may sample to check record quality across large populations. Document **sampling method, size, prioritized risk tiers, period, deviations, and conclusion limits**. Privileged or high-risk access may demand 100% review or deeper scrutiny per policy. A passing sample of 20 rows does not prove 10,000 unsampled rights are accurate.

## 17. Common failures and how to spot them

| Mistake | Why dangerous? | Remedy |
| --- | --- | --- |
| Pulling IdP lists and assuming full access coverage. | App local accounts, DB grants, cloud roles, service accounts get missed. | Independently reconcile apps/IAM/DB/PAM and asset inventories. |
| Asking reviewers only “do you approve?” | Unclear what rights actually do; lacks tenant/role context. | Explain entitlements, scopes, risks, and business duties. |
| Line managers sign off ununderstood cloud admin rights. | Formalistic review lacking domain expertise. | App/privileged owners consult and approve per authority. |
| Letting users self-review their own special access. | Conflict of interest and missing independence. | Fitting reviewers, escalation/cross-review. |
| Omitting baseline snapshots. | Cannot prove which rights existed or changed. | Keep population, sources, timestamps, versions. |
| Filtering extracts without documenting filters. | Drops service accounts or entitled disabled users. | Save queries/scopes, totals, completeness checks. |
| Treating “Revoke” as “Revoked.” | Rights may persist via local accounts, groups, tokens, caches. | Effective-state verification and fitting tests. |
| Closing tickets upon config edits. | Runtime or secondary paths may stay unchanged. | Retest, diff before/after, store evidence. |
| All rows marked Keep without rationale. | Likely uninspected bulk sign-off. | Require risk-tiered rationales, independent sampling. |
| Ignoring ownerless accounts. | Nobody accepts risk accountability. | Assign sponsors or revoke/escalate per policy. |
| Skipping inactive JIT/break-glass at snapshot time. | Misses latent ability to activate high rights. | Inspect eligible assignments and activation histories. |
| Ignoring grants issued post-snapshot. | Final review stops reflecting full population. | Delta reconciliation and supplemental review triggers. |
| Putting unneeded customer PII/identities in evidence. | Audit packages become leak sources. | Minimal identifiers, access-controlled vaults, retention. |
| Reporting “100% reviewed” with 20% unfixed actions. | Confuses decision completion with control effectiveness. | Separate decision completion from verified remediation coverage. |

## 18. Practical exercise: preparing an access review evidence package

**Context:** a multi-tenant payment platform operates user portals, back-office, beneficiary-change approval service, cloud IAM, databases, SSO, vendor accounts, PAM, and logging. During review, assurance finds:

- Three employees transferred departments yet kept payment create or approve entitlements.
- One vendor contract ended yet a local account stays active.
- Two service accounts hold broad admin roles without confirmed sponsors.
- A nested SSO group grants read access across multiple tenants.
- One break-glass account activated during the period; reviewers never received activation logs.
- One admin confirmed revocation yet API tokens remained usable in controlled tests.

**Tasks:**

1. **Finalize scope:** list all identity sources, resources, roles/grants, principal types, and privilege types to review; define snapshot and delta rules.
2. **Analyze risks:** write at least five risk scenarios covering confidentiality, integrity, traceability, and response capability; bind risk owners and policy requirements.
3. **Design population reconciliation:** select HR/vendor, IdP, app, DB, cloud, and PAM sources; explain catching local accounts, inherited group rights, services, and JIT privileges.
4. **Build review table:** at least ten entitlement records with mock principal IDs, tenant/resource scopes, grant paths, fitting reviewers, and Keep/Revoke/Modify/Investigate decisions.
5. **Compile evidence manifest:** source snapshots, completeness checks, reviewer decisions, action tickets, effective-state proof, final report; specify timestamps and access protection.
6. **Set verification criteria:** for revoked rights, verify roles, tokens/sessions, and remaining grant paths as relevant; write at least three safe negative test cases.
7. **Handle exceptions:** propose resolving unlogged break-glass usage, unknown sponsors, and a request to retain high privilege for one change window; specify approval tiers, expiries, triggers.
8. **Report:** calculate final decision rate, verified remediation rate, and overdue high-risk items separately. If 95 rows are signed yet 10 actions remain unretested, explain why “95 rows are safe” cannot be concluded.
9. **Audit walkthrough:** pick one entitlement and describe the full chain source → decision → ticket → effective state → evidence → risk decision; identify info to redact before sharing.

**Pass criteria:** an independent reviewer can confirm **the population had no unreasonable omissions, decisions had authorized approvers, inappropriate access was fixed and verified, and evidence gaps were honestly recorded**. Never count “Revoke” decisions as completed revocations.

## 19. Self-check questions

**1. Does a department head signing a permission sheet prove effective access review?**  
No. Must confirm the sheet covered real rights, reviewers understood entitlements, decisions had proper authority, and revocations were executed and verified.

**2. Should service accounts absent from HRIS be excluded from population?**  
No. They can still hold sensitive rights; assign business or technical owners/sponsors and review by workload.

**3. If a user is removed from an SSO group, are app rights guaranteed gone?**  
Not automatically. Local grants, direct assignments, tokens, sessions, caches, or cross-system rights may remain; verify effective state.

**4. Difference between Keep, Exception, and Investigate?**  
Keep confirms access fits criteria; Exception handles rule deviations under authorized exception workflows; Investigate signals missing facts or final decisions and never counts as passing.

**5. Why capture entitlement snapshots with timestamps and sources?**  
To know exactly which access state reviewers evaluated, at what time, enabling completeness rechecks and explaining pre/post-review changes.

**6. Can you mark “100% reviewed” if every row has a decision yet revocations remain unfixed?**  
Only that decisions were recorded for in-scope rows if completeness and authority hold; **never** conclude deviations are resolved. Report action/remediation verification separately.

**7. Does a privileged role inactive at snapshot time need review?**  
Potentially yes, because eligible access can activate later. Evaluate activation capability, activated rights, durations, and controls per policy scope.

**8. Does an evidence hash prove application export data is accurate?**  
No. Hashes help detect post-creation content tampering, yet do not verify export source, scope, or entitlement meaning; provenance and reconciliation are required.

**9. When can an excess-privilege finding be closed?**  
When changes apply at exact granting sources and post-fix effective access is verified across needed scope, with evidence, verifiers, and updated risks/exceptions.

**10. Do periodic access reviews replace immediate offboarding handling?**  
No. JML/leaver and incident response must meet their respective timelines; periodic reviews inspect alignment and catch residual gaps.

## 20. Key takeaways

**Access review evidence is more than a signed list of rights.** Justified conclusions need three layers: **(1) complete and accurate in-scope population; (2) authorized reviewer decisions with rationale and timestamps; (3) modify/revoke decisions executed, verified at effective access level, and archived with history**. Coverage must span users, privileges, service accounts, inherited rights, temporary grants, and live access paths—while transparently reporting evidence gaps and unfixed items.

In **SECURITY_SECURITY_ASSURANCE**, access review evidence is a concrete link in the chain **risk → access requirement → control → review/test/audit → evidence → finding/remediation → residual risk → decision and continuous monitoring**. Only when each entitlement has reliable data sources, owners, reviewers, decisions, and effectiveness evidence can an organization accountably demonstrate that access remains aligned with security objectives across development and operations.
