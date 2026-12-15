# Justification in Access Requests: Proving Access Need, Limiting Privileges, and Creating Audit Evidence

**Access request justification (business justification)** explains **why a subject needs a specific access right** to perform an **authorized task** on a **defined resource and scope** within an **appropriate time window**. It serves as input for approvers, Identity Governance and Administration (IGA) systems, and access controls to decide **whether a valid basis exists to grant access**.

A justification is not a formality just to "fill in the box." It should help readers answer: **Who needs what permission? To perform which task? On which data/system? Why is existing access insufficient? For how long? Who confirms the need and what evidence supports it?**

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, this topic belongs to the **Access request** chapter and connects to **IAM identity lifecycle management across Joiner–Mover–Leaver (JML)**: verifying identities, creating accounts and granting access upon joining; recomputing access upon role changes; and reviewing/revoking when employment ends. High-quality justifications help **IdP/SSO, SCIM, RBAC/ABAC, service accounts, PAM/PIM, and auditing** coordinate to grant **the right access** while preventing unsubstantiated requests from turning into **residual access**.

**Core Principle:** **"Having a reason" does not equal "being permitted."** A clearly written request must still pass checks for **identity, eligibility, least privilege, data policy, Separation of Duties (SoD), risk level, approval, and revocability**. Conversely, denying a request is not because the sender wrote poorly, but because it **lacks verifiable justification or exceeds policy**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define **access request justification** and distinguish it from **permission descriptions, assigned tasks, evidence, endorsement, approval, and granting decisions**.
2. Write well-informed justifications for **Joiner, Mover, project, temporary, privileged, and workload/service account** requests.
3. Apply the **task – action – resource – scope – duration – verification basis – completion criteria** model.
4. Spot weak justifications such as **"urgent," "same as coworker," "manager said so," "for convenience," and "full access to be safe."**
5. Evaluate data validity: **authoritative sources**, engagement state, project owner, risk tier, approval history, and evidence.
6. Design the workflow **request → validation → review → approve/deny → provisioning → readback → expiry/revoke**.
7. Connect justification with **RBAC/ABAC, tenant/project scope, SoD, JIT/PAM, SCIM, and session/token lifecycles**.
8. Design logging and audit metrics without over-collecting **personal data or secrets**.
9. Handle exceptions, emergencies, and Mover/Leaver events so that **when a justification expires, the access is reviewed or revoked**.

## 2. What Actually Is an Access Request Justification?

An **Access request** is a **proposal** to grant or modify permissions. The **justification** describes the **business purpose** of that proposal, enabling stakeholders to evaluate necessity and validity.

Example:

> "I need read access to Project A's budget report during the December reconciliation period to investigate variances per my assigned finance task; view-only is sufficient—no data export or editing needed. Access needed from Dec 2 to Dec 6. Reference task: FIN-218; project owner confirms report scope."

This statement is verifiable: task, data, action, duration, boundaries, and where to find evidence. Yet it **does not prove by itself** that the sender is truly assigned FIN-218 or that the owner agreed: the system/approver must **verify against trusted sources**.

### 2.1. Concepts to Distinguish

| Concept | Question Answered | Can It Replace Justification? |
|---|---|---|
| **Business justification** | Why is this permission needed for work? | It is the core content to verify |
| **Permission/role description** | What does this permission allow doing? | No: describes capability, not who needs it |
| **Requested scope** | Up to which resource, tenant, environment? | No: scope is a boundary tied to the reason |
| **Request evidence** | What source proves the work was assigned? | No: evidence must link reason and permission |
| **Manager endorsement** | Does the manager confirm the need? | No: the manager may not be the data owner |
| **Approval decision** | Did the authorized party agree to grant? | No: decisions come after validation |
| **Eligibility** | Does the subject qualify to receive access? | No: an active account alone is not business need |
| **Provisioning result** | Has access been applied in the app? | No: an approved request may fail provisioning |
| **Access certification** | Is current access still valid? | Requires original justification and current basis |

**Do not mistake fluent writing for verified truth.** A well-structured justification referencing a fake ticket or an unrelated project resource may still require rejection.

## 3. Why Does IAM Need Verifiable Justifications?

A ticket-driven access system that never asks "why" quickly suffers from **privilege creep**: permissions accumulate without expiration dates, and nobody knows their basis.

Justifications help at three stages:

**Before granting:** Identify a real task, minimal scope, eligible subject, and authorized approvers. Assess whether a new grant is needed or existing permissions suffice.

**During use:** Tie the grant to an approved task, project, contract, or change. If the task closes early, access can be reviewed or revoked because **the underlying basis no longer exists**.

**After use:** During access reviews, audits, or investigations, trace **why access existed** and whether it remained valid at Mover/Leaver time.

### 3.1. Justification Protects Both the Requester and the Organization

- Requesters do not have to guess between "admin" and "read-only"; the system can suggest task-aligned permissions.
- Approvers do not rely on gut feeling or personal favors.
- Application owners see the **resource, sensitivity, and impact** of each grant.
- IAM/IGA tracks expiration milestones, owners, and decision sources for automated review.
- Security/Audit knows who approved, why, and the actual permission state.

**Do not use justification as an employee writing test.** Score **completeness, relevance, and verifiability**, not length or "persuasiveness."

## 4. Seven-Element Framework for a Strong Justification

A practical working model:

| Element | Question | Example |
|---|---|---|
| **1. Business objective** | What is the specific business goal? | Reconcile Project A invoices for December cycle |
| **2. Assigned task** | Which task was assigned to this person? | FIN-218, reviewer assignment |
| **3. Necessary action** | Which actions are required? | `invoice.read`; no `invoice.export` needed |
| **4. Resource boundary** | On which object/tenant/environment? | Invoices in `project-A`, `tenant-vn`, production |
| **5. Time boundary** | When does it start and end? | Dec 2 to Dec 6 or upon task closure |
| **6. Evidence/owner** | Who confirms and in which source? | Project owner + ticket FIN-218 |
| **7. Success/revocation condition** | When does the need end? | Reconciliation approved and report submitted |

Fields can be partially populated by **forms**, **role catalogs**, or **authoritative sources**. Avoid forcing users to write one long paragraph if the workflow stores structured fields separately.

### 4.1. Short Formula

~~~text
To complete [assigned task/objective],
I/workload [subject] need [specific action/role]
on [application/resource + scope],
for [duration or completion condition].
Existing access is insufficient because [gap].
Basis: [ticket/project/owner],
excluding [unneeded permissions/scopes].
~~~

This is a **content template**, not boilerplate text to copy verbatim. Where ticket/HR/VMS data exists, the system should **link IDs and fetch authoritative evidence** rather than making users paste sensitive details into justifications.

## 5. Weak vs. Sufficiently Clear Justifications

| Inadequate Response | Why Insufficient | Clarified Example |
|---|---|---|
| "Need it to work." | Lacks task, resource, scope | "Need to view ticket PRJ-17 assigned for this acceptance test cycle." |
| "Boss told me to grant it." | Fails to identify approved access and data owner | "Manager confirms task; CRM data owner must confirm viewing project customer group." |
| "Give same as An." | Risks cloning An's excess access | "Need `crm_lead_reader` role for Project B; excludes export." |
| "Broader is easier to troubleshoot." | Violates least privilege | "Only need to restart service X in staging during maintenance window." |
| "Urgent." | Lacks event, timestamp, impact | "Incident INC-204 disrupts payments; need JIT service restart for 30 minutes." |
| "For the project." | Unclear which project and when it ends | "PRJ-17, read-only repo, from Dec 4 through acceptance on Dec 12." |
| "Need permanent access." | No justification for standing duration | "Baseline role per approved job code; reviewed on Mover and periodically." |
| "I am trusted." | Personal trust does not describe risk | "Task, actions, and data owner confirmed via request ID." |
| "Need admin to read logs." | Role disproportionate to action | "Only need `logs.read` for the assigned service." |

### 5.1. Long Text Is Not Necessarily Better

A lengthy paragraph listing multiple names, irrelevant internal details, and "I take full responsibility" **does not replace** scope, duration, or approval. A good justification can be concise when structured fields already specify the task and risk.

### 5.2. "Urgent" Is a Priority Attribute, Not Authorization Basis

Urgency may dictate **processing order**, yet does not prove access is permitted. Emergency admin access typically needs **stricter controls**: incident verification, scoped/time-bound grants, auditing, and post-review.

## 6. From Business Purpose to Specific Permissions

Users think in terms of **tasks**, whereas IAM and apps model **permissions, roles, entitlements, API scopes, or groups**. The justification must bridge both layers.

Example:

~~~text
Need: Reconcile invoices for Project A
  ├─ Needed: invoice.read@project-A
  ├─ Possibly needed: report.generate@project-A
  ├─ Not needed by default: invoice.export@all-projects
  ├─ Not needed: invoice.delete
  └─ Not needed: tenant.admin

Output: minimal role/permission meeting the task,
        not necessarily the broadest similarly named role.
~~~

### 6.1. Role Requests Differ From Permission Requests

- **Role request:** Requesting a pre-designed role such as `finance_reader`. Must prove **the user's task aligns with the role**.
- **Permission request:** Requesting a specific action like `invoice.export`. Must explain **why the baseline role is insufficient**.
- **Access package:** Requesting a predefined multi-app bundle. Must verify **which items inside the package are genuinely needed** and constrain scope.
- **Exception request:** Requesting access outside default policy. Requires extra rationale and risk controls.

Saying "need reporting permissions" is insufficient to grant **every** permission inside a role if that role includes sensitive `admin` or `export` capabilities.

### 6.2. Do Not Blindly Infer Access From Job Titles

Titles like "Accountant," "SRE," or "Team Lead" may help suggest roles, yet **specific tasks, tenant, project, functions, and engagement state** determine desired access.

For sensitive requests, the system can ask: *Why are permissions already granted by your current role insufficient for this task?*

## 7. Scope Is Part of the Justification, Not a Minor Technical Detail

The same action can carry vastly different risks depending on scope.

| Scope Dimension | Narrow Scope | Riskier Broad Scope |
|---|---|---|
| **Tenant** | `tenant-A` | all tenants |
| **Project** | `project-17` | entire portfolio |
| **Environment** | `staging` | `production` |
| **Resource** | single database/view | entire cluster or all databases |
| **Data class** | aggregated data | raw PII/sensitive data |
| **Action** | `read` | `export`/`delete`/`admin` |
| **Duration** | single maintenance shift | indefinite standing access |
| **Delegation** | act for self | act on behalf of many subjects |

A strong justification for `log.read@staging` **does not remain valid** if the request changes to `log.delete@production`. Whenever scope changes, re-evaluate both justification and required approvals.

### 7.1. Avoid Copying Another Person's Permissions

Someone doing the same job may hold extra grants outside the baseline role: emergency access, direct ACLs, past projects, or lingering unjustified rights. **"Grant like person X"** should only be a **pattern-analysis hint**, never a decision to clone everything.

### 7.2. Scope Must Be Enforced at the Resource Server

If a request says `project=A` yet the API only checks `role=reader` without verifying project, writing scope in the justification **will not stop cross-project access**. Enforce RBAC/ABAC or resource-level authorization at the PEP/API.

## 8. Duration: Until When Is Access Needed?

**Access duration** should match the task's lifespan. However, routine baseline roles should not be mechanically forced onto short TTLs.

| Case | How to Reason About Duration |
|---|---|
| Job-based baseline role | Effective while engagement/role remains valid; reviewed on Mover and periodically |
| Project access | Aligned to project/assignment milestones, with expiry or event-driven revocation |
| Maintenance privilege | JIT with operational window and short TTL per policy |
| External contractor | Never exceeds verified contract/engagement end date |
| Incident access | Tied to incident and recovery milestone; subject to post-review |
| Long-running workload | Tied to workload lifecycle, owner, and credential policy |
| SoD/risk exception | Typically requires explicit expiry, risk acceptor, and compensating controls |

### 8.1. Clock-Based Expiry vs. Event-Driven Expiry

A grant may terminate when:

- `expiresAt` is reached.
- The ticket/project closes early.
- The user switches teams or leaves the task.
- A contractor's engagement ends.
- Approval is withdrawn.
- Security flags the account as high risk.
- A role or policy is retired under governance.

**Good designs combine time-bound expiry with event-driven revocation.** Do not keep access active until an end date once the justification disappears earlier.

### 8.2. Grant TTL Differs From Token/Session TTL

PIM may report a JIT grant expired while an open database session still retains admin privileges. Determine **when effective permissions at the target must stop**, not merely when the workflow marks the grant expired.

## 9. Evidence: Linking Justification to Authoritative Sources

Justification is the **requester's claim**; evidence enables the organization to **verify that claim**.

| Evidence Category | Appropriate Source | What to Verify |
|---|---|---|
| Task/project | Project system, issue/change ticket | Project is active, user is assigned |
| HR relationship | HR or VMS | Engagement matches identity and valid dates |
| Resource ownership | Application/data catalog | Owner genuinely holds approval authority |
| Role eligibility | IAM/IGA role catalog | Role matches job/assignment |
| Existing access | Target app/directory/IdP | Genuine gap vs. mapping bug |
| Change approval | Authenticated approver workflow | Proper tier, no prohibited self-approval |
| Emergency incident | Incident management | Severity, scope, and incident commander |
| Workload purpose | Service catalog/CMDB/deployment registry | Workload has active owner and purpose |

**A URL or ticket ID typed by a user is not self-proving.** The workflow must query authoritative sources or require confirmation from an authorized reviewer.

### 9.1. Do Not Demand Pasting Entire Records

To prove a contractor holds a contract, a request usually only needs an **engagement ID**, milestone, or verified status signal from VMS. Do not require pasting passports, ID numbers, full contracts, or out-of-scope personal data.

### 9.2. Evidence Can Change

Tickets get canceled, users are unassigned, sponsors change, or projects close. Good justifications **link to live references** or undergo periodic rechecks rather than relying purely on stale snapshots.

## 10. Who Can Submit Requests and On Whose Behalf?

In IAM, distinguish:

- **Requester:** Submits the form/ticket.
- **Beneficiary/subject:** Person or workload receiving access.
- **Manager/sponsor:** Confirms work relationship or need.
- **Resource/data owner:** Holds authority over the resource.
- **Approver:** Makes the approval decision at the right step.
- **Provisioning operator/system:** Implements the grant.
- **Auditor/reviewer:** Reconciles and verifies post-grant.

**The requester is not always the beneficiary.** A manager can request for a Joiner, helpdesk can open tickets for users, or automation can request for a service principal. The justification must clarify **who actually receives access**, never assuming it is whoever clicked "Submit."

### 10.1. Prevent Requesting and Self-Approving

For sensitive privileges, a requester or beneficiary should not be able to **write the justification, self-approve, provision, and verify completion** when policy requires separation of duties.

### 10.2. Sponsor Differs From Data Owner

A manager can confirm an employee is assigned to Project A, yet exporting customer data may require separate **data owner or application owner** approval. "Manager agrees" in the justification does not substitute for data owner consent when required by policy.

## 11. Approval Is Not the Only Verification Layer

A request passes through multiple validation layers:

1. **Request completeness:** Are description, resource, scope, duration, and basis present?
2. **Identity/eligibility:** Are the beneficiary's identity, account, engagement, and subject type valid?
3. **Policy validation:** Are requested permissions compatible with role, action, tenant, and data?
4. **Risk/SoD:** Are there functional conflicts or overly broad privilege escalations?
5. **Business approval:** Is the task real and is the access needed?
6. **Resource owner approval:** Does the resource permit that operation?
7. **Provisioning:** Target system provisions the exact approved access.
8. **Readback:** Do actual permissions and duration match?
9. **Review/revocation:** Once the justification ends, is the grant handled?

An approver clicking **APPROVED** only confirms the authorized decision—**it does not guarantee the SCIM connector applied the role, nor that the role grants no broader access than described**.

### 11.1. Decisions Can Request Edits, Not Just Approve/Deny

If duration or scope is missing, offer **RETURN_FOR_INFORMATION** with specific questions rather than forcing full resubmission or guessing.

If a request asks for `admin` to view logs, a reviewer can **suggest `logs.read`** and require sender confirmation; **do not silently grant a different role** if the process requires fresh consent/approval.

## 12. Access Request Data Model With Dedicated Justification

Illustrative JSON for a structured request:

~~~json
{
  "requestId": "AR-2026-1248",
  "requesterId": "P-2048",
  "beneficiary": {
    "kind": "HUMAN",
    "canonicalId": "P-2048",
    "engagementId": "ENG-713"
  },
  "requestedAccess": {
    "applicationId": "invoice-app",
    "permission": "invoice.read",
    "tenantId": "tenant-vn",
    "resourceScope": {
      "projectIds": ["PRJ-17"]
    },
    "environment": "production",
    "validFrom": "2026-12-02T09:00:00+07:00",
    "validUntil": "2026-12-06T18:00:00+07:00"
  },
  "businessJustification": {
    "purpose": "Reconcile invoices for December cycle",
    "assignedTaskRef": "FIN-218",
    "whyExistingAccessInsufficient": "Current role only views dashboards",
    "successCondition": "Reconciliation report confirmed by owner",
    "exclusions": ["invoice.export", "invoice.delete", "tenant.admin"]
  },
  "evidenceRefs": ["FIN-218", "PRJ-17-OWNER-ASSIGNMENT"],
  "requestedRiskTier": "SYSTEM_CALCULATED",
  "approvalState": "PENDING_REVIEW"
}
~~~

**Values are illustrative.** The schema is not an OAuth, SCIM, or specific IGA vendor standard. In production:

- **Subject, engagement, assignment, and tenant membership** must be retrieved/verified from trusted sources.
- `requestedRiskTier` must not be client-dictated if risk drives approvals.
- `approvalState` must not be arbitrarily editable to `APPROVED` by the sender.
- Effective permissions still depend on target application policies.
- Never treat `exclusions` as automatic proof that the API blocks those permissions.

### 12.1. Must Justification Be Stored as Free-Form Text?

No. A system can combine **structured dropdowns** (purpose, ticket, scope, expiry) with a **short natural-language description**. Structure aids verification and reconciliation while still allowing explanations when tasks fall outside templates.

**Do not force users to select "other" and lose all context.** Define validation rules by request type and risk tier.

## 13. Workflow From Justification to Effective Access

~~~mermaid
flowchart TD
    A["Requester: task + justification<br/>resource, action, scope, time"] --> B["Validation<br/>complete data, valid subject"]
    B --> C["IAM/IGA checks eligibility<br/>HR/VMS, role catalog"]
    C --> D["Policy + risk + SoD<br/>least privilege"]
    D --> E{"Needs extra basis?"}
    E -->|Yes| F["Return specific questions<br/>do not auto-elevate"]
    F --> A
    E -->|No| G["Appropriate approver<br/>manager/data owner/security"]
    G --> H{"Approval?"}
    H -->|Deny| I["DENIED: store reason code<br/>and minimal notice"]
    H -->|Approve| J["Provision role/grant<br/>exact scope + expiry"]
    J --> K["Target readback<br/>role, ACL, and effective access"]
    K --> L{"Meets policy?"}
    L -->|No| M["PENDING_VERIFICATION<br/>exception + owner"]
    L -->|Yes| N["ACTIVE / READY<br/>audit + lifecycle triggers"]
    N --> O["Revalidate/Expire/Revoke<br/>Mover/Leaver/project close"]
    O --> P["Revocation readback<br/>sessions/tokens/access as needed"]
~~~

### 13.1. Request States to Understand Accurately

| Illustrative State | Meaning | Do Not Confuse With |
|---|---|---|
| `DRAFT` | Sender is composing | Request entered workflow |
| `SUBMITTED` | Request received | Already approved |
| `NEEDS_INFORMATION` | Missing basis or scope | User permanently lacks eligibility |
| `UNDER_REVIEW` | Policy/owner evaluating | Access granted |
| `APPROVED` | Conditional grant decision made | Target applied access |
| `DENIED` | Rejected under current basis | Account disabled |
| `PROVISIONING` | Sending commands to target system | Effective access is accurate |
| `ACTIVE_VERIFIED` | Readback confirms grant applied | Access lasts forever |
| `REVOKE_PENDING` | Due for revocation / unverified | Completely revoked |
| `CLOSED_VERIFIED` | Completed per workflow criteria | All enterprise access paths checked if outside scope |

This is a **reference model**, not a standard enum. Define exact transition rules, authorized actors, and required evidence.

## 14. A Good Justification Must Align With RBAC and ABAC

**RBAC** assigns permissions by role; **ABAC** evaluates subject, resource, action, and context attributes. The justification must align with **the conditions actually enforced**.

Example:

~~~text
Subject:
  role: finance_reader
  engagement: ACTIVE
  allowedProjects: [PRJ-17]
  tenant: tenant-vn

Request:
  invoice.read@PRJ-17
  Dec 2 -> Dec 6
  reason: FIN-218

Policy:
  PERMIT if subject active
  AND valid role
  AND tenant and project match
  AND grant active within time window
  AND no other deny policy applies.
~~~

**Justification does not grant `finance_reader` by itself.** The role must be properly approved/provisioned. **Request scope must bind to API policies**; if the backend fails to check `projectId`, access can leak outside approved boundaries.

### 14.1. Overgrant Warning

If the catalog only contains `finance_admin` (read, delete, export, user management) while the user only needs to view invoices, even the clearest justification **cannot make an overly broad role valid**.

Locate a smaller role/permission, ask the application owner to refine the catalog, or route through time-bound exception governance.

## 15. Separation of Duties: Valid Reasons Can Still Be Denied

**SoD** stops one individual from holding permission combinations enabling fraud or lacking oversight.

Example:

~~~text
User already holds:
  invoice.create

User requests:
  invoice.approve

Justification:
  "Covering for a colleague on leave."

Problem:
  New access could allow self-approving invoices they created.
~~~

"Short-staffed" may be true, yet does not automatically override SoD policy. Consider:

- Can duties go to another **independent approver**?
- Can the role be restricted to transactions not created by that user?
- Are **compensating controls, risk approval, logging, and expiry** required?
- If exceptions are forbidden, must the outcome be **DENY** despite operational urgency?

**Do not rename permissions** to hide conflicts. Constraints must inspect **effective permissions** and relationships between subjects and resources/transactions.

### 15.1. Prevent Self-Approval When Prohibited by Policy

Particularly for admin privileges, policy changes, and sensitive exports, the workflow must check requester, beneficiary, approver, and owner to avoid conflicts of interest.

## 16. Privileged Access Justifications Must Be Stronger

When requesting **PAM/PIM, cloud admin, database admin, production deploy, or secret access**, justifications must specify:

1. Verifiable **change/incident/task**.
2. **Required actions**, avoiding "full admin to be safe."
3. **Target/environment**: exact server, database, cluster, tenant.
4. **Time window**: start time, TTL, early termination condition.
5. **Accountable actor** and approval/SoD workflow.
6. **Authentication/step-up level** if required by policy.
7. **Audit/session controls** and post-expiration verification.

Sufficiently clear example:

> "Execute change CHG-9812: restart payment service `payment-worker-prod-1` after config update, 20:00–20:30 on Dec 5. Needs `service.restart` on that single service; no root shell or global admin required. Service owner confirms change and monitors results."

### 16.1. JIT Limits Time, It Does Not Validate Purpose

A global admin role granted for 15 minutes can still be excessive for restarting one service. Combine **Just-in-Time** with **Just-Enough Access** and resource policies.

### 16.2. Break-Glass Does Not Mean "Skip Justification"

In emergencies with no time for normal approvals, use a **designed break-glass procedure**. Still capture **incident ID, actor, purpose, timestamp, scope, logs, and post-review** per policy. Never allow a client-sent `emergency=true` flag to bypass all controls.

## 17. Justifications for Contractors and Federated Partners

Contractors may sign in via a **partner IdP** or internal account. Justifications must tie to **engagement/sponsor and resources managed by the host organization**, not merely partner authentication.

Example:

~~~text
Beneficiary: Contractor C-901, engagement ENG-77
Sponsor:     Project owner of PRJ-17
Purpose:     Test new payment flow version
Action:      test-result.read
Resource:    PRJ-17 / staging
Window:      Dec 4 through acceptance on Dec 10
Evidence:    Project task QA-312 + active engagement
Excluded:    production, customer data export, admin roles
~~~

### 17.1. SSO Sign-In Eligibility Does Not Grant Project Access

Federation metadata/SSO authenticates identity, without creating permissions. IAM may map `(iss, sub)` or equivalent subject identifiers, provision accounts via SCIM/APIs, and assign project-scoped roles.

### 17.2. Multiple Engagements Require Separate Justifications

If a contractor holds contracts A and B, requests for A must carry **A's justification and expiry**. Once A ends, A's grants cannot persist simply because the account stays active for B.

## 18. Justifications for Service Accounts and Workloads

A **workload** may need OAuth scopes, secret access, job execution, or API calls. It has no "direct manager" or "personal task," yet still requires an **owner-backed business/technical justification**.

| Field | Example |
|---|---|
| **Workload identity** | `svc-report-sync` |
| **Technical owner** | Data Platform Team |
| **Purpose** | Sync approved report metrics |
| **Requested action** | `reports.read` |
| **Resource/audience** | Reporting API, `tenant-vn`, production |
| **Credential** | Managed identity or approved client auth mechanism |
| **Duration** | Follows workload lifecycle; reviewed periodically and at decommission |
| **Change reference** | DEP-414 |
| **Exclusions** | No `reports.delete`, no IAM admin rights |
| **Verification** | Workload calls API with right scope and is denied outside scope |

### 18.1. Do Not Treat the Service Account Creator as the Beneficiary

A developer creating a service principal does not mean permissions granted to that principal are **that person's permissions**; they are two separate identities. However, someone able to edit pipelines or read secrets can act **indirectly** with workload privileges, requiring transitive privilege evaluation.

### 18.2. When the Owner Moves or Leaves

The purpose "nightly report sync" can remain valid after an owner leaves. **Transfer ownership, verify the workload is still needed, rotate/review known credentials, and remove excess permissions**, rather than deleting the service account and causing outages or leaving it orphaned indefinitely.

## 19. Do Not Treat Justification Content as Verified Security Data

Justifications are usually **requester-entered text**. Systems must treat them as **untrusted input**, even on employee-only forms.

Risks include:

- Misstating projects, permissions, or durations to gain broad access.
- Citing fake tickets/owners to deceive approvers.
- Injecting "bypass policy" instructions into the description.
- Pasting sensitive data or secrets into free-text fields.
- Exploiting Markdown/HTML or special payloads against review UIs/logs if rendered unsafely.
- Using urgent rhetoric to apply pressure instead of evidence.
- Attempting to alter `approvalStatus` or `riskLevel` via client APIs.

### 19.1. Backend Checks Are Essential

Robust controls go beyond UI buttons:

- Authenticate requester and verify authorization to request for the beneficiary.
- Validate canonical IDs, tenant, engagement, target, and subject type.
- Cross-check scope and entitlements against the valid catalog.
- Protect server/approver-only fields.
- Enforce size limits and sanitize/encode text when rendering.
- Verify tickets/evidence via authoritative connections.
- Never execute directives embedded in free text.
- Audit justification edits after request approval.

### 19.2. AI Assistants Can Help Draft, Never Approve for Humans

Assistive tools can suggest clearer task phrasing, spot missing resources/expiries, or perform **preliminary** risk classification. However:

- AI cannot independently verify the user was genuinely assigned the task.
- Never fabricate approvals, spoof owners, or invent non-existent evidence.
- Never auto-grant roles merely because the prose sounds plausible.
- Discourage placing sensitive information into prompts/logs.
- Actual access decisions must follow authoritative workflows and policies.

## 20. Checking Justification Quality With Structured Rules

A validation layer can verify **completeness and structural consistency** before routing to reviewers. Python pseudocode example:

~~~python
# Pseudocode: verifies data completeness and structural consistency,
# not an engine for APPROVE decisions or provisioning access.
def validate_justification(request, authoritative):
    issues = []

    if not request.get("businessPurpose"):
        issues.append("MISSING_BUSINESS_PURPOSE")

    if not request.get("requestedPermission"):
        issues.append("MISSING_PERMISSION")

    if not request.get("applicationId"):
        issues.append("MISSING_APPLICATION")

    if not request.get("resourceScope"):
        issues.append("MISSING_RESOURCE_SCOPE")

    if not request.get("taskRef"):
        issues.append("MISSING_TASK_REFERENCE")

    start = request.get("validFrom")
    end = request.get("validUntil")
    if start is not None and end is not None and end <= start:
        issues.append("INVALID_TIME_WINDOW")

    # Never rely on self-asserted status from the requester.
    beneficiary_id = request.get("beneficiaryId")
    actual_engagement = authoritative.lookup_engagement(beneficiary_id)

    if actual_engagement is None:
        issues.append("UNKNOWN_BENEFICIARY")
    elif not actual_engagement.is_eligible_for_request():
        issues.append("INELIGIBLE_ENGAGEMENT")

    # Result only indicates issues to review.
    # Approved/Denied must come from authoritative engines and workflows.
    return {
        "readyForReview": len(issues) == 0,
        "issues": issues
    }
~~~

**Limitations:** This is pseudocode, not production-ready code. Real time comparisons must parse formats, timezones, and handle nulls; task/evidence verification, SoD, role catalog, scope, risk, and policy checks must be executed by authoritative systems/personnel.

### 20.1. Do Not Score Purely by Length

A 30-word sentence with ticket, scope, and TTL can be sufficient. A 500-word essay can completely omit resource or evidence. Quality scores should reflect **decision-making sufficiency**, not character count.

### 20.2. Do Not Auto-Reject Every Non-Standard Request

A novel task lacking a role template may be legitimate. Route it to detailed review to **design appropriate access**, rather than forcing the user onto a broad role due to catalog gaps.

## 21. Classifying Requests and Justification Depth by Risk

Applying one questionnaire to every permission makes **low-sensitivity reads** cumbersome while leaving **production deletions** under-controlled. Tailor depth to risk.

| Request Group | Example | Factors to Emphasize |
|---|---|---|
| **Baseline access** | Standard Joiner role | Job/engagement and role eligibility from HR/IAM |
| **Standard additional access** | Project read access | Task, project, owner, and expiry |
| **Sensitive data access** | Customer data export | Data purpose, classification, scope, DLP/approval |
| **Privileged access** | Production admin | Change/incident, action, target, JIT, step-up, SoD |
| **High-risk exception** | Outside catalog or SoD | Alternatives, risk owner, compensating controls, TTL |
| **External contractor** | Project system | Engagement, sponsor, resource, contract dates |
| **Non-human access** | Service client scope/API | Workload owner, purpose, audience, credential |
| **Emergency break-glass** | Incident recovery | Incident, emergency purpose, logging, post-review |

**Risk tiers must never be decided solely by the requester.** They derive from resource classification, permission catalog, environment, subject type, and risk policy.

### 21.1. Controlled Automated Processing

For standard roles with clear verifiable conditions, organizations can use **policy-based auto-approval**. Justification can derive from **governed tasks/roles**, rather than forcing repetitive manual prose.

**Auto-approval does not mean lacking basis:** The system must log **the rule, input data, timestamp, and policy version** as decision rationale for auditability.

## 22. Justification in the Joiner Lifecycle

**Joiner** covers identity verification, account creation, and provisioning access for work. For standard roles defined in the **role catalog**, some permissions may stem from **birthright access** rules.

Example:

~~~text
Joiner: new Finance employee
Source: HR event with personId, position, department, effectiveAt
Role catalog: finance_reader per approved job assignment
Justification provenance:
  "Baseline access per Finance role policy"
  Policy reference: ROLE-FIN-READ-v4
  Authoritative event: HR-JOIN-902
  Effective window: while engagement remains valid
~~~

### 22.1. Must New Hires Write a Justification for Every Permission?

Not necessarily. For **baseline permissions**, business needs may already be established by role engineering and HR/IGA policy, where **policy rule + authoritative assignment** acts as the rationale for eligible auto-provisioning.

However, **exceptions, unusual scopes, or privileged rights** require explicit justification and risk-based extra approval.

### 22.2. Do Not Copy a Predecessor's Permissions

The previous employee may have joined extra groups, worked on other projects, or kept unrevoked temporary rights. "New hire replaces A so grant identical access to A" is dangerous rationale. Check **current duties and the approved catalog** instead of copying old direct grants.

### 22.3. Access Must Not Activate Prior to Permitted Milestones

Pre-creating an account before the start date does not authorize enabling job permissions before `effectiveAt`. Justifications must align with **engagement dates**, especially for sensitive data or contractor accounts.

## 23. Justification in the Mover Lifecycle

When an employee **changes departments, roles, locations, or projects**, access needs change. Justifications for new access must be evaluated alongside **old access to remove**.

Example:

~~~text
Mover event: P-2048
Old assignment: Sales / Project-A
New assignment: Finance / Project-B

Request:
  invoice.read@Project-B
  Justification: Assigned B reconciliation per FIN-218
  Effective: from role transfer date

Must concurrently review:
  lead.export@Project-A
  quote.approve@Project-A
  old direct ACLs and roles in apps
~~~

### 23.1. "Need New Access" Is Not a Reason to Keep Old Access

A common failure is workflows **only adding** Finance access while ignoring obsolete Sales roles. During Mover, IAM must compute **desired vs. effective access** and examine each permission's grant source.

### 23.2. Legitimate Handover Cases

A transferring employee may need to **retain one old permission for three days for handover**. This requires a **separate justification** with:

- Confirmed handover task.
- Accountable owners in both old and new teams.
- Minimal permissions on exact resources.
- Firm end timestamp.
- Controls for any SoD or sensitive data risks.
- Revocation command and readback post-handover.

Never leave all old roles active indefinitely "just in case."

### 23.3. A Single Subject With Multiple Engagements

When engagement A ends while B stays active, IAM must revoke grants tied to **A's justification** without deleting valid B access. Store **grant provenance**: request, engagement, role, sponsor, resource, and timestamps.

## 24. Justification in the Leaver Lifecycle

**Leaver** removes or narrows the basis for previously valid permissions. A request approved last year **does not remain valid merely because the ticket still reads `APPROVED`**.

Workflow should:

1. Ingest the Leaver event from HR/VMS with **identity and effective timestamp**.
2. Identify all related requests/grants, roles, accounts, and direct ACLs.
3. Evaluate which entitlements belong to the ended engagement.
4. Revoke groups/roles and accounts in IdP/directory/SCIM/apps per policy.
5. Terminate related sessions, refresh/access tokens, PATs, SSH keys, API keys, and secrets.
6. **Read back** actual permissions on mandatory targets/APIs.
7. Track incomplete items as exceptions with owners and SLAs.
8. Retain evidence explaining why access was terminated.

### 24.1. Do Not Renew Grants Once the Beneficiary Is a Leaver

If the system receives a request to "extend project access by one week" while HR/VMS indicates the engagement is `ENDED`, the request must be **checked against eligibility**. Never let old tickets override authoritative status.

### 24.2. Old Justifications Remain Audit Evidence, Not Access Basis

Post-revocation, historical justifications remain in audit logs per retention policy to explain **why access was once granted**. They must never serve to **auto-restore roles** upon a Rejoiner event.

## 25. Renewals, Re-Requests, and Justification Reviews

An expiring request may need an **extension**. Renewal must not simply update an end date in the database while skipping validation.

### 25.1. Questions Before Extending

- Has the prior task finished? If not, why?
- Does the beneficiary still hold the right role, team, tenant, and engagement?
- Does the project owner confirm ongoing need?
- Can the active permission's scope be narrowed?
- Have new SoD conflicts or risks emerged?
- Is MFA/approval refresh needed for privileged or sensitive data access?
- How will old tokens/sessions and grants be handled?
- Are there limits on extension count or total duration?

**Never allow infinite extensions** on exception access just because a user clicks "extend." If the need becomes **permanent**, revisit **role engineering and the role catalog** rather than turning temporary grants into unmanaged standing privileges.

### 25.2. Risk-Based Reviews

High-risk access requires tighter review schedules; baseline roles can be reviewed on Mover or periodic cycles per policy. Every review must check **whether the justification still holds**, rather than asking managers a blanket "keep all?"

## 26. Tying Justification to Grant Provenance and Effective Access

**Grant provenance** is the lineage explaining where a permission originated and why:

~~~text
Grant: invoice.read@Project-A
  Beneficiary: P-2048
  Requested via: AR-2026-1248
  Business task: FIN-218
  Approved by: Finance Data Owner
  Effective window: Dec 2–Dec 6
  Provisioned to: Invoice app / group G-41
  Verified at: target role + resource-level deny tests
  Revoked because: task completed
  Final readback: access denied after Dec 6
~~~

If the same permission comes from **two distinct sources**, removing one grant can leave effective access active through the other. For instance, both Finance Reader and a direct ACL grant `invoice.read`. Thus, **closing a request ≠ losing access** if another source backs it.

### 26.1. Desired vs. Effective

~~~text
Desired access:
  Entitlements still permitted per JML + policy

Effective access:
  Actions actually permitted by target/API

ToGrant:
  Desired - Effective (accounting for all grant sources)

ToRevoke:
  Effective - Desired

Completion:
  Verify via appropriate scoped readback/negative tests.
~~~

This is a conceptual model; real environments involve nested groups, deny rules, ABAC, multiple engagements, and caches. Never delete a valid grant from engagement B simply because engagement A expired.

## 27. Linking Request → Approval → Provisioning → Verification

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Requester / Beneficiary
    participant R as Access Request / IGA
    participant H as HR/VMS + Task system
    participant O as Manager / Data owner
    participant S as IdP / SCIM Connector
    participant A as Application / API
    participant V as Audit / Verification

    U->>R: Justification, task, scope, and duration
    R->>H: Check identity, engagement, assignment
    H-->>R: Authoritative source state
    R->>R: Evaluate risk, policy, SoD, least privilege
    R->>O: Route request with evidence
    O-->>R: Approve / Deny / Need more info
    R->>S: Provision per scope and validity if approved
    S->>A: Create/update grant
    A-->>R: Operation response
    R->>V: Request readback
    V->>A: Check role/ACL and effective access
    A-->>V: Actual state
    V-->>R: Verified or exception
    R->>R: Track expiry/Mover/Leaver
    R->>S: Revoke when justification ends
    R->>V: Reconcile revocation and audit
~~~

**Actual sequences may vary** depending on role catalog, SCIM support, and products. Yet responsibilities must stay clear: **request is proposal**, **approval is decision**, **provisioning is operation**, **verification is proof that access exists or no longer exists**.

## 28. Common Risks When Handling Access Request Justifications

| Risk | Example | Appropriate Control |
|---|---|---|
| **Generic justification** | "Need it to work." | Forms requiring task, resource, scope, evidence |
| **Copy privilege creep** | "Grant same as predecessor." | Role catalog, least privilege, direct grant review |
| **False task reference** | Citing ticket unrelated to beneficiary | Validate against authoritative task/assignment source |
| **Approval confusion** | Manager approves in place of data owner | Route by permission/resource owner |
| **Urgency pressure** | "Urgent, approve now, no questions." | Incident validation, JIT, and post-review |
| **SoD bypass** | Requesting create + approve rights | Policy conflict detection, independent review |
| **Excessive scope** | Requesting `global.admin` to read logs | Constrain action/target/TTL |
| **Cross-tenant access** | Using Role A against Data B | Tenant-bound grants and API authorization |
| **Stale justification** | Project closed yet access stays active | Event triggers, reviews, and auto-expiry |
| **Hidden local permission** | SCIM removes group yet ACL stays | Effective access reconciliation |
| **Token/session residual** | Grant expired yet session retains rights | Session/token lifecycle and readback |
| **Service owner departed** | Workload keeps admin with no owner | Owner reassignment, secret review |
| **Secret disclosure in form** | Pasting passwords/API keys into reason box | Warnings, minimization, secret scanning, incident handling |
| **Free-text injection** | Content attempting to control workflow or UI | Treat as data, encode, enforce backend policy |
| **Unbounded extension** | Perpetually extending temporary rights | Expiry policies, approval refresh, role redesign |
| **Incomplete audit** | Unclear who approved or why | Versioned reasons, decisions, and readback trail |

### 28.1. Defending Approvers Against Social Engineering

A message claiming "CEO requested this" or "we'll lose a customer if delayed" **is not grounds to bypass policy**. Approvers must verify the requester and event through **trusted channels**; systems should provide pre-designed emergency escalations rather than relying on personal familiarity.

### 28.2. Protecting Free-Text Data

Justifications may contain customer names, project codes, or internal conditions. Restrict access by role, manage retention, encode on display, and **never copy tokens, passwords, or ultra-sensitive data** into logs/tickets.

## 29. Auditing: Which Justifications to Log and How

An audit record should answer **why access was requested, who evaluated it, what decision was made, and the final outcome**.

~~~json
{
  "requestId": "AR-2026-1248",
  "beneficiaryId": "P-2048",
  "requesterId": "P-2048",
  "requestedEntitlement": "invoice.read@PRJ-17",
  "businessPurposeCode": "PROJECT_RECONCILIATION",
  "justificationVersion": 2,
  "taskRef": "FIN-218",
  "evidenceStatus": "VERIFIED",
  "riskTier": "SYSTEM_ASSESSED_STANDARD",
  "policyVersion": "access-request-v7",
  "approval": {
    "decision": "APPROVED",
    "approverRole": "finance-data-owner",
    "decisionTime": "2026-12-01T16:00:00+07:00"
  },
  "grant": {
    "target": "invoice-app",
    "validUntil": "2026-12-06T18:00:00+07:00",
    "effectiveAccessVerified": true
  },
  "correlationId": "IAM-REQ-1248"
}
~~~

This is **illustrative data**, not generated production evidence. Log full **reason/evidence references**, while avoiding storing tokens, passwords, OTPs, secrets, full HR files, or out-of-purpose personal data.

### 29.1. Why Version Justifications?

If a user edits the justification after an approver approves, the decision may no longer reflect current content. Store:

- Content/version viewed by the approver.
- Edit timestamp, editor, and modified fields.
- Re-approval requirement whenever scope, TTL, or task changes.
- Decisions bound to a **specific version**, never to a mutable overwritten text field.

### 29.2. Do Not Turn Justifications Into a Secret Store

An engineer might write "the DB password is currently ..." to prove operational context. That is invalid business justification and exposes credentials. **Block/minimize and handle exposure** per security procedures, replacing descriptions with secret-free task references.

## 30. Quality Metrics for the Access Request Process

| Metric | What to Measure? | Misinterpretation to Avoid |
|---|---|---|
| **Justification completeness** | Share of requests with required task/action/resource/scope/time/evidence | Filled fields do not prove truthfulness |
| **Evidence verification rate** | Share of task/owner/engagement refs cross-checked | Having a ticket ID does not equal verified |
| **Least-privilege correction** | Requests narrowed in scope/role before grant | Do not treat edits as requester failure |
| **Return-for-info rate** | Share needing clarification and reasons | High rates may point to confusing UI |
| **Approval correctness** | Did approvers hold proper authority and pass SoD? | Fast approval is not necessarily safe |
| **Time-to-verified-access** | From valid request to verified grant | Do not equate with approval time |
| **Overgrant after approval** | Actual rights exceeding approved scope | Must inspect target/API |
| **Expired-justification access** | Grants still active despite expired task/TTL | Prioritize clearing residual access |
| **Extension frequency** | How often temporary rights get extended | May signal need to improve role catalog |
| **Missing-owner requests** | Requests lacking verifiable resource owners | Avoid "unowned" permissions |
| **SoD violations** | New permissions conflicting with existing grants | Consider all effective access sources |
| **Mover/Leaver convergence** | Time from event to verified revocation | Dispatching revoke is not completion |
| **Privileged exception aging** | How long special rights await expiry/removal | Never allow permanent exceptions |
| **User experience** | Ease of expressing and processing valid requests | Do not weaken security just to save time |

**No single SLA fits all access.** Targets must adjust to data sensitivity, risk, business need, subject type, and each app's provisioning/revocation capabilities.

## 31. Practical Scenario A: "Grant Same as Coworker"

**Context:** An joins Sales as a Joiner and submits "grant all permissions like Binh because we have the same role." Binh has worked for years and holds `customer.export` plus old project admin rights.

**Error if approved directly:** Cloning Binh's account gives An unnecessary privileges beyond her task.

**Proper handling:**

1. Verify An has an active engagement and job assignment.
2. Locate `sales_representative` in the approved catalog.
3. Identify the exact project, tenant, and actions An actually needs.
4. Route out-of-standard access through separate review with business evidence.
5. Provision accurate scope and verify API blocks export/admin.
6. Record rationale based on role/assignment, not Binh's identity.

**Lesson:** A coworker is a **reference signal**, not an **authoritative permission source**.

## 32. Practical Scenario B: Mover Asks to Keep Old Access for Handover

**Context:** Mai moves from Finance to Operations on Dec 10, yet asks to retain `invoice.export` until month-end "in case handover needs it."

**Points to clarify:**

- Is there a concrete handover task requiring **export**, or can Finance staff supply the reports?
- Which resources/tenants apply, and how is data bounded?
- Which owner accepts continuing the grant?
- When does the handover milestone end?
- Does keeping the permission violate SoD with her new role?

**A valid option if approved:** A tightly scoped exception grant for a specific task, with TTL, logging, minimal export rights, and post-expiry readback. Without sufficient basis, deny and suggest handover execution by the original team.

**Lesson:** **Changing roles does not confer a right to retain all historical privileges.**

## 33. Practical Scenario C: Incident Needing Production Admin

**Context:** Payments suffer a severe outage; the on-call engineer requests "global system admin immediately."

**Assessment:**

1. Is there a confirmed incident ID?
2. Which specific service/cluster needs action?
3. Can `service.restart` or `deployment.rollback` replace global admin?
4. Are JIT/PAM, approval, or procedural break-glass needed?
5. How long is access needed and who is accountable?
6. Are all actions logged and verifiable via readback/revocation?

A strong justification ties to **incident, action, target, TTL, and evidence**, not merely a sense of urgency.

**Lesson:** Emergencies can alter the **approval path**, not eliminate governance and post-review.

## 34. Practical Scenario D: Service Account Requests Data Deletion Rights

**Context:** A data aggregation job requests `storage.delete@production` with justification "clean up old data." The job creator became a Leaver, yet the account still runs.

**Issues:**

- No current owner.
- Unclear which data gets deleted.
- No verified retention policy or authorization to purge.
- `delete@production` impact may exceed business intent.

**Resolution:**

1. Identify workload ID, new owner, and active purpose.
2. Check retention policy and resource classification.
3. Scope actions to permitted buckets/prefixes, avoiding cloud admin.
4. Check backup/restore safeguards or data approvals as needed.
5. Apply duration or workload-lifecycle rules with protected credentials.
6. Test allowing the target path and denying out-of-scope paths.
7. Record evidence, reviewer, and revocation upon job retirement.

**Lesson:** **Workload justifications must be verifiable**, not "inherited" from a departed script author.

## 35. Practical Scenario E: Approver Consents Yet App Grants Broader Access

**Context:** The data owner approves Lan for `report.read@PRJ-17` for 5 days. The SCIM connector maps that request to the app's `report_admin` role, granting export/delete across all projects.

**Assessment:** **Approval does not legitimize an overgrant** caused by bad mapping. Even with a valid business justification, actual access exceeds what was approved.

**Handling:**

1. Do not mark the request `ACTIVE_VERIFIED` when the target role exceeds scope.
2. Fix role mapping across IAM, groups, SCIM, and the app.
3. Propose narrower access or enforce scoped authorization in the app.
4. Until least privilege is enforceable, do not grant broad permissions against policy.
5. Run negative tests on other projects and export/delete functions.
6. Audit mapping changes, owners, and security decisions.

**Lesson:** **Clear justification + valid approval** remain insufficient if the **target cannot enforce those boundaries**.

## 36. Practical Scenario F: Leaver and Automated Renewal Requests

**Context:** Contractor Binh holds `repo.write@PRJ-17` until Dec 15. On Dec 12, VMS ends the engagement early. An automated workflow renews the request because the project ticket remains open.

**Mistake:** The workflow prioritizes an old ticket over **the authoritative engagement state source**.

**Handling:**

- Halt/deny renewals once the beneficiary loses eligibility.
- Remove target groups/roles and block sessions/tokens per policy.
- If the account serves another engagement, revoke only PRJ-17 access.
- Verify negative access on the repository/API, not just ticket status.
- Record revocation reason as **engagement ended**, even though historical justification was valid.

**Lesson:** **Justifications have a lifecycle**, not a perpetual access pass.

## 37. Self-Check Questions

**Question 1.** Why is "I need this permission to do my job" an inadequate justification?

**Hint:** It lacks task, action, resource, scope, duration, and verifiable basis.

**Question 2.** A manager approves exporting sensitive data; is data owner approval still needed?

**Hint:** Depends on policy. Manager confirms the task, not necessarily resource authority; check the approval matrix.

**Question 3.** Can a valid justification override SoD?

**Hint:** No. SoD and policy may mandate `DENY` or require compensating controls/separate approval.

**Question 4.** Is "urgent" sufficient justification to request global admin?

**Hint:** No. Incident/change, action, target, TTL, verification, and auditing under emergency procedures are required.

**Question 5.** Why shouldn't Joiners be granted access by cloning a predecessor's account?

**Hint:** Predecessors may have accumulated exceptions/direct grants or stale permissions.

**Question 6.** The same permission came from two roles. Does expiring one request guarantee losing the permission?

**Hint:** No. Consider grant provenance and effective access from other roles/ACLs.

**Question 7.** Does a service account need a justification even though no human signs in?

**Hint:** Yes. Record workload identity, owner, purpose, actions, audience/resource, and lifecycle.

**Question 8.** Should users paste entire contracts into justifications?

**Hint:** No, if engagement ID and VMS status suffice; minimize unnecessary personal data.

**Question 9.** A request is `APPROVED`, yet the application has not provisioned access. Can it be reported complete?

**Hint:** No. Provisioning and readback are required.

**Question 10.** A grant's TTL just expired, yet a database admin session remains open. Is it fully revoked?

**Hint:** No, if effective access remains usable against policy; target sessions/tokens must be terminated.

**Question 11.** A Mover asks to retain old permissions "for easy handover." What is needed?

**Hint:** Specific handover task, bounded actions/resources, owner, TTL, SoD check, and post-expiry readback.

**Question 12.** What should happen if free-text justification contains a password or API key?

**Hint:** Contain exposure, follow security/secret incident procedures, avoid propagating into logs; replace with task references.

## 38. Checklist for Reviewing an Access Request Justification

- [ ] **Task:** Is a verifiable business objective described?
- [ ] **Right subjects:** Are requester and beneficiary identified with trusted account mappings?
- [ ] **Eligibility:** Do HR/VMS/role catalogs confirm engagement, position, and effective dates?
- [ ] **Permission:** Are requested actions/roles explicit and aligned with the task?
- [ ] **Resource:** Are application, tenant, project/environment, and in-scope data specified?
- [ ] **Least privilege:** Avoids requesting export/delete/admin when read suffices?
- [ ] **Gap:** Explains why existing permissions fall short?
- [ ] **Time:** Defines validity window or clear end/revocation conditions?
- [ ] **Evidence:** Ticket, assignment, owner, or change cross-checked against trusted sources?
- [ ] **Approval:** Manager/data owner/security authorized and no policy-violating self-approval?
- [ ] **SoD:** Conflicts checked against existing grants, including direct grants and inherited roles?
- [ ] **Risk:** Data/privilege tier assessed by system/owner rather than self-selected by sender?
- [ ] **JIT:** For privileged/temporary access, are TTL, sessions, and actions constrained?
- [ ] **RBAC/ABAC:** Can roles/attributes/resource scoping be enforced at target/API?
- [ ] **Joiner:** Avoids cloning predecessors and prevents activation before effective dates?
- [ ] **Mover:** Plans old access removal, handover exceptions, and multi-engagement boundaries?
- [ ] **Leaver:** Old justifications cannot extend access once engagements end?
- [ ] **Service account:** Workload has owner, purpose, credential lifecycle, and human-independent scope?
- [ ] **Privacy:** Free of passwords, tokens, HR files/contracts, or superfluous sensitive data?
- [ ] **Workflow integrity:** Free text cannot manipulate approval/risk/grant states?
- [ ] **Provisioning:** SCIM/API or connectors can provision the exact approved scope?
- [ ] **Readback:** Target roles, ACLs, and effective access verified, including negative cases?
- [ ] **Audit:** Versioned justification, evidence sources, approver, policy, and timestamps stored?
- [ ] **Expiry/review:** Triggers set for time, project, Mover/Leaver, or approval revocation?
- [ ] **Exceptions:** Unverified items have owners, remediation deadlines, and compensating controls?
- [ ] **No conflation:** `APPROVED` ≠ `PROVISIONED` ≠ `ACTIVE_VERIFIED` ≠ `REVOKED_VERIFIED`?

## 39. Conclusion

**Access request justification bridges real-world work and IAM access decisions.** A strong justification need not be long, yet must specify **an authorized task, necessary actions, specific resources/scope, duration, verification source, and termination conditions**, allowing reviewers and systems to evaluate against **least privilege, SoD, and policy**.

In practice, justification **does not create permissions**. **IdP/SSO** establishes identity; **IAM/IGA** governs roles and lifecycles; **SCIM/APIs** push changes to apps; **RBAC/ABAC** enforces resource decisions; **PAM/PIM** controls privileges; and **auditing and readback** verify outcomes. For **Joiners**, rationale binds to initial duties; for **Movers**, new rationale accompanies removing old access; for **Leavers**, past rationale no longer justifies holding access; and **service accounts** demand dedicated owners and technical rationales.

**Only when justifications are verified, grants are provisioned with exact scope and duration, and access is demonstrably revoked when needs expire does an Access Request truly deliver "the right person, the right access, at the right time" while reducing residual access.**
