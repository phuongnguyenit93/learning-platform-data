# Separating view, edit, export, and delete permissions

A support agent is permitted to **view** a learner's name and email to answer a login request. If the system uses a single `student_admin` role for all operations, that agent might inadvertently gain permission to **edit** grades, **export** the school's entire learner roster, or **delete** certificate records. Conversely, a learner having the right to request erasure of their data does not mean they can directly invoke deletion across every table, including others' data or records retained under legal obligations.

This lesson belongs to the **Access and Authorization** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. **Separating view, edit, export, and delete permissions** (*action-level authorization / separation of privileges*) treats personal data access as a chain of decisions across **actor, action, resource, record, data fields, purpose, tenant, context, and lifecycle**. It is a core building block of Privacy by Design, purpose limitation, minimization, transparency, sharing governance, retention/deletion, subject rights, and privacy impact assessments.

> **Principle:** Permission to **view** does not imply permission to **edit**; permission to **edit** does not imply permission to **bulk export**; permission to **export** does not imply permission to **delete**. Someone may be permitted to view **a few fields of one record for one task** while being denied all four similar actions on another record, tenant, or purpose. **Every action must be granted, enforced, and verified independently.**

## 1. Learning Objectives

After this lesson, you can:

1. Clearly distinguish **view, edit, export, and delete** by their impacts on confidentiality, integrity, availability, subject rights, and data flows.
2. Design a least-privilege matrix for learners, instructors, support, academic affairs, analysts, security, privacy personnel, and service accounts.
3. Combine **RBAC**, **ABAC**, **ReBAC**, **tenant scoping**, object ownership checks, and **purpose binding** to prevent overbroad grants.
4. Distinguish **authentication**, **authorization**, **lawful processing conditions**, and **consent** where applicable.
5. Place enforcement checks at APIs, services, queries, background jobs, data warehouses, object storage, and vendors; never rely on hiding UI buttons.
6. Design **minimal view** screens, **reconciled edit** flows, **scoped/output-controlled exports**, and **workflow-driven deletions with statuses and exceptions**.
7. Apply **separation of duties**, two-person approval, temporary access, and break-glass commensurate with risk.
8. Build audit logs sufficient for accountability without copying personal content into audits.
9. Test BOLA/IDOR, BFLA, field-level authorization, mass assignment, bulk export, cross-tenant, stale tokens, replay, and restores.
10. Explain why **a subject's right to request erasure** differs from **system permission to run DELETE**, and why one successful delete command does not prove complete removal across all destinations.

## 2. Why must each action be separated?

A catch-all permission flag like `can_manage_students=true` hides multiple hazards:

| Task the user needs | Right-sized permission | Risk of granting "manage all" |
| --- | --- | --- |
| Support verifies an account | View select fields, scoped by ticket and tenant | Unneeded grade edits or data exports |
| Instructor grades work | View own class submissions and edit grades within window | Viewing other schools' learners or deleting certificates |
| Academic affairs reissues certificates | View profile and create controlled edit request | Directly altering or deleting issued history |
| Analyst views trends | View scoped aggregate metrics | Drilling down to emails, submissions, or exporting full warehouse |
| Subject requests data copy | Initiate request and download approved result | Self-downloading others' profiles |
| Privacy staff handles erasure request | Triage/approve request scope | Holding DBA rights to drop any table |
| SRE recovers an incident | Temporary infrastructure rights | Accidentally altering business profile records |

Failing to separate actions increases the **blast radius**: one compromised account, one API flaw, or one mistake impacts far more people.

### 2.1. Four types of impact

- **View** (*view/read*): exposes information; even a single read can infringe privacy without modifying any data.
- **Edit** (*edit/update*): alters accuracy of profiles, grades, permissions, consent states, or academic records.
- **Export** (*export/download/share*): moves data across a different control boundary, enabling bulk duplication and carrying recipient obligations.
- **Delete** (*delete/erase/destroy*): removes data or stops recoverability; without controls, it can harm evidentiary rights, retention duties, and availability.

Risk does not always scale linearly from view to delete: **exporting 100,000 profiles** can cause greater harm than editing one field; deleting one record is not necessarily worse than **viewing sensitive health data**. Authorization must weigh **action × sensitivity × scope × consequence**.

## 3. Authorization model: who does what on which data and why?

An authorization decision requires at minimum:

```text
ALLOW only if:
  authenticated principal is trusted
  AND action is individually authorized
  AND object belongs to permitted tenant/scope
  AND requested fields/rows are permitted
  AND processing purpose is approved and applicable
  AND subject rights/restrictions and data lifecycle allow this use
  AND contextual checks or required approvals succeed
  OTHERWISE DENY
```

This is a design model, not a formula replacing law. **Technical permission does not automatically make personal data processing lawful.** Someone holding `marketing_analyst` may be blocked from using grade tables for ads even if their IAM group holds broad warehouse read privileges.

### 3.1. Distinguishing the questions

| Term | Question | Do not confuse with |
| --- | --- | --- |
| Authentication | "Who are you?" | "Can you edit grades?" |
| Authorization | "Can you perform this action on this object?" | "Is the processing purpose lawful?" |
| Purpose/lawful review | "Does the data activity for this purpose meet conditions?" | "Does the caller have export rights?" |
| Consent where applicable | "Which purpose scope did the subject consent to, and is it valid?" | "Does an admin have access rights?" |
| Ownership/relationship | "What relationship do you have to the object?" | "Knowing the object's ID" |
| Workflow approval | "Did the high-risk operation pass approval?" | "JWT contains the word admin" |

A system must answer **all relevant questions**, rather than letting one checkbox or one JWT role decide everything.

## 4. Legal principles and reference practices

### 4.1. Vietnam

**Personal Data Protection Law No. 91/2025/QH15**, effective **01/01/2026**, provides the basis for evaluating personal data usage per scenario:

- **Article 4** specifies data subject rights, including rights related to knowledge, consent, access, rectification, and requesting erasure subject to statutory conditions.
- **Article 9** governs consent where applicable: subjects must clearly know scope, purpose, parties, and related rights; consent must be clear, specific, and per purpose; silence is not consent.
- **Article 18** addresses storage, access, retrieval, and other operations affecting personal data in accordance with law, agreements, and related regulations.
- **Article 19** sets specific cases where processing does not require consent under strict conditions. Never shoehorn an arbitrary purpose into an exception.
- **Article 37** assigns parties responsibilities for management/technical measures, determining purposes, safeguarding subject rights, and preventing unauthorized collection.

**Decree 356/2025/NĐ-CP** guides implementation of the Law, and may relate to exercising rights, organizing safeguards, and impact assessments depending on the activity. **The law does not mandate a single 4-column RBAC table for every app**; separating permissions is a technical/governance measure helping fulfill accountability commensurate with risk.

### 4.2. GDPR and technical standards

Under **GDPR**, where applicable:

- **Article 5(1)(b), (c), (e), (f)** address purpose limitation, minimization, storage limitation, and security.
- **Article 5(2)** covers accountability.
- **Articles 6/9** govern lawful bases/conditions for processing and special categories of data.
- **Article 25** covers data protection by design and by default, under which accessibility must be limited per purpose.
- **Article 32** covers technical/organizational measures appropriate to risk, ensuring confidentiality, integrity, and availability.
- **Articles 12–23** govern transparency and data subject rights, with corresponding conditions/exceptions.

**OWASP Authorization Cheat Sheet** recommends least privilege, **deny by default**, checking authorization on every request, and backend enforcement. **OWASP API Security Top 10 — API1:2023 BOLA** warns against using another object's ID to read, modify, or delete resources. **NIST SP 800-53 Rev. 5** includes controls **AC-3** (access enforcement), **AC-5** (separation of duties), and **AC-6** (least privilege).

**Distinction:** Vietnamese law and GDPR are distinct legal frameworks; OWASP/NIST are control guidelines, not "compliance certificates". This lesson translates privacy requirements into testable authorization decisions.

## 5. Classifying resources and sensitivity before granting access

Separating actions works only when you know **what is being protected**.

| Data/resource group | Examples | Access considerations |
| --- | --- | --- |
| Basic account | Email, login ID, auth status | Users view partially; Support views limited |
| Contact profile | Phone, address, emergency contact | Not open to all instructors |
| Enrollment | Class, subject, course | Scoped by class/tenant and business role |
| Individual submissions | Files, free text, metadata | May contain data of multiple people |
| Grades/certificates | Scores, edit history, certificates | High integrity and edit-approval needs |
| Consent/preferences | Per-purpose choices, versions, evidence | Staff must not toggle on behalf of subjects |
| Rights requests | DSARs, status, verification, outputs | May hold sensitive files; narrow access |
| Logs/events | IPs, IDs, errors, events | May still constitute personal data |
| Reports/warehouse | Raw, pseudonymized, aggregate | Grant by identifiability, purpose, and inference risk |
| Children/sensitive records | Minor learner or health data | Extra access limits/protections per applicable conditions |
| Backups, keys, crosswalks | Snapshots, ID-mapping keys | Infra rights do not equal business rights |

**One object can span multiple data tiers.** Viewing a learner record does not mean viewing health notes or support tickets; editing a display name does not mean editing grades; exporting a summary table does not mean exporting raw rows.

## 6. Action matrix: view, edit, export, delete

| Action | Unit of control | Primary risk | Minimum verification required |
| --- | --- | --- | --- |
| **VIEW** | Resource, record, field, row, tenant | Inappropriate disclosure | Relationship to object, purpose, field projection |
| **EDIT** | Record, field list, version | Data corruption, exceeding authority | Separate update right, field allowlist, version/source-of-truth |
| **EXPORT** | Dataset, row/field scope, format, recipient | Bulk duplication and lost downstream control | Dedicated export privilege, purpose, volume, approval if needed, expiry |
| **DELETE** | Object, delete type, retention, destinations | Data loss, wrong person deleted, missed destinations | Separate right, scope, workflow, exceptions, reconciliation |

### 6.1. Sub-permissions that must not be merged

- `VIEW_LIST` differs from `VIEW_DETAIL` or `VIEW_SENSITIVE_FIELD`.
- `EDIT_PROFILE` differs from `EDIT_GRADE`, `EDIT_CONSENT`, or `EDIT_ROLE`.
- `EXPORT_AGGREGATE` differs from `EXPORT_PERSONAL_ROWS` and `EXPORT_BULK`.
- `REQUEST_DELETE` differs from `APPROVE_ERASURE`, `EXECUTE_ERASURE`, and `PURGE_BACKUP`.
- `READ_AUDIT` differs from `CHANGE_POLICY`; policy editors should not edit audit evidence by default.
- `DOWNLOAD_OWN_DATA` under subject rights differs from internally exporting an entire class roster.

A complex system may need dozens of action IDs, yet **should not create pointlessly tiny permissions**. Base them on real risk and tasks, keep names consistent, and maintain owners and tests.

## 7. Role-based permission matrix for a learning platform

The table below is a **design example needing evaluation**, not a legal ruling. Every "✓" implies **tenant, class, data category, and purpose constraints**.

| Role | View | Edit | Export | Delete |
| --- | --- | --- | --- | --- |
| Learner | Own permitted profile/work/scores | Certain self-managed personal fields | Request/download own copy per workflow | Submit request, no direct hard delete |
| Instructor | Assigned class submissions/progress | Grades within workflow/window | Permitted class reports, no raw export by default | Never delete certificate records |
| Support agent | Limited fields per ticket | Edit select fields with verification | Not by default; separate workflow if needed | Intake request, never self-delete |
| Academic affairs | Scoped course/certificate records | Academic edits with audit/approval | Approved reports by class/term | Request retention/erasure via workflow |
| Analyst | Aggregates/pseudonyms in approved datamart | Never edit source of truth | Aggregates per output policy | Never delete operational records |
| Marketing | Lists for approved purposes | Limited preference workflows | Exports approved per purpose/basis | Never delete learning records |
| Privacy/DSAR handler | Records needed for verified case | Coordinate corrections via owners | Deliver data to exact subject per evaluated scope | Triage/coordinate erasure, no DBA superuser |
| Security/SRE | Logs/metadata for task | Permitted infra/configs | Minimal logs under controlled incident response | Recovery/purge per runbook, never edit grades |
| Data owner | View metrics and data within task | Approve changes per authority | Approve exports per policy | Approve retention/erasure per workflow |
| Service account | Minimal dataset for function | Only needed tables/fields | Only approved destinations | Only assigned lifecycle operations |

### 7.1. Never bundle all permissions into an "admin" role

A **Platform admin** managing systems does not automatically need to read submissions, view health notes, edit grades, or download learner lists. School A's **Tenant admin** must have zero access to School B. A **Database admin** with broad technical capability requires guardrails, monitoring, and dedicated processes—not treating it as a normal business permission.

## 8. RBAC, ABAC, ReBAC, and least privilege principles

### 8.1. RBAC — role-based

RBAC uses roles to assign baseline actions like `teacher:grade:edit` or `support:profile:view_limited`. Strength: easy governance of functional groups; weakness: roles rarely carry **which class, which tenant, which record, and which purpose**.

### 8.2. ABAC — attribute-based

ABAC checks attributes of caller, resource, environment, and action:

```text
principal.role = "teacher"
principal.assignedClasses contains record.classId
principal.tenantId = record.tenantId
action = "grade.edit"
record.gradeStatus = "draft"
now is inside approved grading window
purposeId = "course_assessment"
=> grant edit of specific fields, not export/delete
```

Never bake every attribute into a month-long JWT. Dynamic attributes like teaching assignments, account locks, post-withdrawal rights, or record statuses must be checked against authoritative current sources.

### 8.3. ReBAC — relationship-based

ReBAC models relationships: instructor **is assigned to** class X; learner **is subject of** record Y; representative **has verified authority** per case; Support agent **is assigned ticket** T. Having a relationship is still insufficient if the action exceeds purpose: an instructor viewing class grades cannot export school-wide phone numbers.

### 8.4. Sensible combination

Designs typically combine:

**RBAC determines function → ReBAC determines object relationship → ABAC determines tenant, fields, time, purpose, and policy → workflow evaluates high-risk tasks.**

Enforce **deny by default** when no explicit policy matches; never treat "no deny rule" as an implicit allow.

## 9. Separating *permission* from *legal entitlement* and consent

Inside a system, these realities can coexist:

- Staff hold technical `export_personal_data` permission on certain profiles;
- Organization **lacks processing eligibility** to send data to a new partner;
- Data subject consented only to platform emails, not sharing profiles with recruiters;
- Data carries a processing restriction order;
- Processors may act only on the controller's documented instructions.

**Technical permissions never override those limits.** Decisions should have two layers:

1. **Processing eligibility gate**: purpose, statutory conditions, data class, consent/rights where applicable, retention, recipients.
2. **Actor authorization gate**: which person/service acts on which records/fields with what permission and approval.

Passing Layer 1 still does not give every employee read access. Passing Layer 2 still does not legitimize out-of-purpose processing. Keep separate evidence for both.

## 10. Designing backend authorization flow

An architecture applying *policy decision* and *policy enforcement*:

```mermaid
flowchart LR
    U["User / Service"] --> API["API Gateway: authentication"]
    API --> PEP["Service Policy Enforcement Point"]
    PEP --> PDP{"Policy Decision Point"}
    PDP --> PIP["Policy Information: role, tenant, relation, purpose, restriction"]
    PDP --> PAP["Approved Policy Registry"]
    PDP -->|"Deny"| ERR["403/404 per anti-disclosure rules"]
    PDP -->|"Allow with scope"| RES["Resource Query/Command"]
    RES --> DB[("DB / Object Store / Queue")]
    DB --> OUT["Controlled Projection / Export Job / Workflow"]
    PEP --> AUD["Minimal Audit Evidence"]
    RES --> AUD
```

The **PEP** must enforce the verdict; never call the PDP and ignore its result. The **PDP** evaluates action, resource, tenant, purpose, requests/approvals, and timestamp. The **PIP** supplies attributes from trusted sources. The **PAP** governs policies and versions with accountable owners.

### 10.1. Checks at every critical layer

- **Gateway:** initial authentication and coarse throttling; insufficient for object-level authorization.
- **Application service:** checks action and record, field, tenant, purpose.
- **Database/object store:** least privilege, RLS/column privileges, and storage path limits.
- **Background workers:** re-verify scope before actual execution; never blindly trust queue messages.
- **Export/download endpoints:** verify job owner, approved outputs, expiry, recipient.
- **DSAR/lifecycle:** verify requester, approver, operation type, and all destinations.

An API relying solely on a hidden UI button is trivially bypassed via direct requests. **The backend is the decision authority.**

## 11. View permissions: narrowing scope and returned fields

View permissions are often underestimated because they "do not change data". Yet viewing sensitive info for even one person can cause severe harm.

**Viewing tiers to consider:**

- Viewing search **list** results (IDs/display names and minimal fields only).
- Viewing scoped profile **details**.
- Viewing **sensitive fields** only when the task is approved.
- Viewing data via **screenshots, logs, traces, dashboards, files** also requires control.
- Viewing one's own records under a verified account differs from viewing another's records.

### 11.1. Avoid "masking in the frontend"

**Anti-pattern:** API returns `name, email, phone, homeAddress, healthNote` and the frontend displays only `name, email`. The rest sits in JSON/network traffic, readable via DevTools.

**Better approach:** API relies on policy to **project exact fields** or splits endpoints/DTOs by function. Sensitive data should never leave the backend if the caller lacks view permission.

### 11.2. Search and listing are also data reads

An endpoint `GET /students?email=...` can disclose whether an individual exists, belongs to a class, or has a certain status. Restrict filters, returned fields, result counts, pagination, tenants, and probing patterns. Do not assume returning only record counts is safe if overlapping filters deduce individuals.

## 12. Edit permissions: protecting integrity and authoritative fields

Edit permissions must clarify **which fields may change, by whom, under what conditions, and against which version**.

Examples:

| Field | Who may propose edit | Approver/authority | Rules |
| --- | --- | --- | --- |
| Display name | Subject or support per workflow | Backend/owner verification as needed | Constrain fields, preserve appropriate state |
| Contact email | Subject after proper verification | Account workflow | Never accept a new email as proof of another's rights |
| Assignment grade | Class instructor or academic affairs | Per grading rules; may need reviewer | Block post-lock edits outside correction workflow |
| Name on issued certificate | Subject requests rectification | Authorized unit | Reissue/correct with evidence |
| Optional consent | Subject via valid channel | Consent service records evidence | Staff never toggle arbitrarily for subjects |
| Role/tenant/ownership | Admin via IAM workflow | Security/governance approval | Block mass assignment self-privilege |
| Retention/legal hold | Authorized administrator | Governance/legal workflow | Never reachable from user profile edit |

### 12.1. Mass assignment and field tampering

A profile update endpoint might receive:

```json
{
  "displayName": "Sample Learner",
  "email": "sample@example.test",
  "grade": 100,
  "role": "platform_admin",
  "tenantId": "another-school",
  "marketingConsent": true
}
```

If the server blindly persists all keys, `profile.edit` morphs into grade, tenant, role, and consent tampering. **Backend field allowlists** and action-scoped policies are mandatory; unknown fields should be rejected or safely handled per contract. Never treat data-type schema validation as a substitute for authorization.

### 12.2. Concurrent updates and erroneous edits

- Use optimistic concurrency or versions to prevent "last write wins" from overwriting valid data.
- Enforce source of truth: edits must execute in the service owning the data.
- Record minimal controlled before/after states; avoid flooding audits with sensitive data.
- Maintain rollback/correction procedures without deleting evidence that must be preserved.
- When source data changes, track downstream copies/features/BI/processors needing sync and reconciliation.

## 13. Export permissions: a distinct action from viewing

**Exporting data** creates a copy that can leave the system's query boundaries. Downloading CSV, XLSX, PDF, JSON, ZIP, sending email attachments, bulk APIs, webhooks, CRM syncs, or sharing download links can all be **exports/transfers** even if the UI says "View report".

Questions before exporting:

1. Does the user hold **dedicated export permission**, beyond view access?
2. Which data categories, subjects/tenants, and time ranges?
3. Do purpose and processing conditions permit creating this copy?
4. Is the recipient an individual, internal unit, processor, or separate controller?
5. Can an **aggregated report or minimal fields** be exported instead of every record?
6. Where is the file stored, who can download it, for how long, and can links be revoked?
7. Are approvals, step-up authentication, or special reconciliation needed due to scale/sensitivity?
8. What happens if data changes or the subject exercises rights post-export?

### 13.1. Export tiers

| Tier | Example | Appropriate control |
| --- | --- | --- |
| Export aggregate metrics | Course completion rates | Small-group, tenant, recipient checks |
| Export single own profile | Subject receives their data | Identity verification, scope, third-party data check |
| Export one assigned class | Instructor needs roster for task | Minimal columns/headcount, permission workflow |
| Bulk export personal data | Academic affairs exports whole school | Separate export privilege, risk-based quotas/approvals |
| Export to third party | CRM, vendor, partner school | Roles, purpose, legal conditions, and contracts |
| Export sensitive/children's data | File with sensitive records | Enhanced approvals/safeguards per case |
| Full-system admin/backup export | Recovery or migration | Special infrastructure permission, never a reporting action |

**Not every export requires two-person approval**; approval tiers depend on risk, policy, and law. However, export must never inherit VIEW permissions merely by sharing `GET /reports`.

### 13.2. Downloaded data is hard to "revoke"

Canceling a signed URL only stops subsequent downloads; files already downloaded by recipients can persist. Prioritize **minimizing content, lifetimes, recipients, and purposes before generating files**. DLP, watermarks, link expiry, and logs are supporting layers—not replacements for export authorization and recipient obligations.

## 14. Delete permissions: do not equate erasure requests with DELETE commands

A learner requesting profile erasure does not mean the system should immediately run `DELETE FROM students WHERE id = ?`. Before executing, evaluate:

- Have the subject/representative been properly verified?
- Which **data, purposes, and systems** does the request cover?
- Are there distinct retention obligations, disputes, restrictions, or legal exceptions?
- Is others' data embedded in group work/tickets?
- Which destinations apply: sources, caches, search, warehouse, processors, logs, backups?
- Should one purpose stop instead of deleting everything?
- Who is authorized to **triage**, **approve**, **execute**, and **reconcile**?

### 14.1. Four distinct permissions in the deletion flow

1. `DELETE_REQUEST_CREATE` — subject or authorized agent submits request.
2. `DELETE_SCOPE_REVIEW` — accountable person determines rights, exceptions, and scope.
3. `DELETE_EXECUTE_SCOPED` — service authorized to execute approved decisions on scoped destinations.
4. `DELETE_VERIFY_COMPLETE` — person or system reconciling real outcomes before responding.

**Never grant `DELETE_EXECUTE_SCOPED` to all Support staff merely because they intake DSARs.** Likewise, never let a deletion service self-decide legal exceptions.

### 14.2. Soft delete, hard delete, hiding, and restriction

| Operation | Technical meaning | Caution |
| --- | --- | --- |
| Hide/deactivate | Not shown or cannot log in | Record still exists; never claim it was deleted |
| Soft delete | Marked deleted, data remains | May still be queried/used by ETL unless blocked |
| Hard delete | Removes row in one store | Leaves caches, backups, vendors unresolved |
| Purge/anonymize | Deep removal in corresponding scope | Must assess irreversibility and derived data |
| Restrict processing | Retained but use restricted per conditions | Not deletion; enforce policy at usage points |
| Retention exception | Retain subset needed for valid obligation | Separate purpose and access, with expiry/reconciliation |

**Use truthful status wording**: "received", "in progress", "completed within scope" rather than "deleted everywhere" without evidence.

## 15. DSAR: subject rights and staff permissions are two layers

A **Data Subject Access Request (DSAR)** is a workflow for organizations to review and fulfill statutory subject rights. Subject rights **do not equate** to direct permissions on administrative APIs.

Examples:

| User intent | UI action | Internal execution permission |
| --- | --- | --- |
| "Show me my data" | Submit access request | Verify and export exact scope, excluding others' data |
| "Name on certificate is wrong" | Submit rectification request | Academic affairs verifies source, corrects, syncs |
| "Send me a copy" | Initiate portability/copy flow | Scoped DSAR export, protected download and delivery |
| "Stop sending ads" | Change choice/objection as applicable | Policy halts purpose within scope across workers |
| "Delete my account" | Request closure/erasure | Triage records, handle exceptions and relevant destinations |

Never use A's access request as grounds to hand A an entire class CSV. When a representative requests a child's or another's data, verify **authority and scope** under applicable law; never rely solely on knowing an email or name.

### 15.1. Consent and deletion

Withdrawing marketing consent may require stopping consent-dependent activities; it **does not automatically delete academic records** processed under another valid basis. Conversely, an approved erasure request cannot be deemed complete while warehouses or recipients continue using data within the halted scope.

## 16. Separation of duties: requester, approver, and executor

High-impact operations may warrant **separation of duties**, for example:

- Export requesters do not self-approve bulk exports.
- Post-lock grade editors do not self-approve historical changes.
- Erasure triagers hold separate authority from execution services.
- IAM permission editors do not self-approve and delete their own audit logs.
- DB backup operators do not unilaterally approve AI data use.

### 16.1. Sensitive task approval flow

```mermaid
sequenceDiagram
    participant U as Requester
    participant W as Workflow
    participant P as Policy / Privacy Reviewer
    participant E as Executor
    participant A as Audit / Reconciliation
    U->>W: Request sensitive export/delete/edit + reason
    W->>W: Verify role, scope, purpose, data
    W->>P: Request approval per risk policy
    alt Denied or missing conditions
        P-->>W: Deny + authorized reason
        W-->>U: Not executed
    else Valid active approval
        P-->>W: Approval ID, scope, and expiry
        W->>E: Scope-locked command / job token
        E->>E: Re-verify permissions and state at point of use
        E->>A: Per-destination outcomes and evidence
        A-->>U: Truthful status
    end
```

Never simulate maker-checker with "one person clicking twice across two accounts". Approval requires a distinct accountable identity, locked volume/scope, expiration, and anti-tampering after approval.

## 17. Temporary access and *break-glass*

Emergencies sometimes require elevated rights to recover systems or protect data. **Break-glass** is a controlled exception mechanism, not "using root because it's faster".

A sound design includes:

- Defining eligible emergency events and tasks;
- Strong authentication and logging justification/ticket;
- Granting only necessary permissions for short durations;
- Monitoring actions and firing appropriate alerts;
- Never authorizing out-of-purpose exports or unlawful record deletion;
- Automatic revocation and post-event review;
- Separating infrastructure operators from data-scope deciders.

**Not every incident needs or permits opening read access to all personal data.** Recovery can use encrypted/masked snapshots and verify availability without staff inspecting learner records.

## 18. Attack paths: BOLA, BFLA, IDOR, and bulk operations

**BOLA — Broken Object Level Authorization:** user is allowed to call an endpoint yet swaps IDs to act on unauthorized objects.

```text
GET /api/tenants/A/students/123      -> 200 (right object)
GET /api/tenants/A/students/124      -> ? (must check record rights)
PATCH /api/grades/999                 -> ? (do not check teacher role alone)
DELETE /api/submissions/other-id      -> ? (never trust ID in URL)
```

**BFLA — Broken Function Level Authorization:** user lacks permission for a function, e.g., calling `POST /admin/exports` directly despite UI hiding it.

**IDOR** is a form of direct reference vulnerable to scope bypass when authorization lacks; unpredictable UUIDs **do not replace object permission checks**.

### 18.1. Frequently overlooked bypass paths

- UI hides the Export button while the endpoint stays open.
- `POST /reports/run` accepts `format=csv` under VIEW instead of EXPORT rights.
- `PATCH` API accepts `role` or `tenantId` outside allowlists.
- GraphQL resolver checks role only at root while nested fields leak sensitive data.
- Bulk endpoint checks only the first ID yet processes an array of 1,000 IDs.
- Signed URL issued without binding exact user/ticket and TTL.
- Worker runs with a tenant-wide service token without verifying job scope.
- Cache key omits tenant, user scope, and purpose.
- Dashboard export differs from query API/BI/warehouse export.
- SQL join via crosswalk turns pseudonymous data identifiable without permission.

**A clean UI does not prove a secure API.** Negative tests must hit endpoints directly and check off-UI data paths.

## 19. Action- and resource-level policy: verification contract

A policy record should include:

| Component | Example | Who supplies |
| --- | --- | --- |
| `principalId`, `role`, `tenantMembership` | Instructor assigned to class A | Authoritative IAM/HR/assignment service |
| `action` | `grade.view` / `grade.edit` / `grade.export` / `grade.delete` | Standardized endpoint operation |
| `resourceType`, `resourceId` | `GradeRecord:GR-123` | Backend resolved from DB |
| `resourceTenant`, `ownerId` | School and class tied to record | Trusted data source |
| `fieldScope` | `score`, `feedback`, excluding `healthNote` | Policy/schema registry |
| `purposeId` | `course_assessment` | Evaluated business workflow |
| `processingConditionRef` | Review/basis per activity | Privacy/legal governance |
| `subjectRestriction` | Restriction/erasure state per scope | Rights service |
| `approvalRef`, `expiresAt` | Approved export job within expiry | Approval service |
| `dataVersion` | Grade version being modified | Source of truth |
| `decision`, `policyVersion` | Allow/Deny and version | PDP |

Client inputs are merely **requests**, never trusted attributes. The backend must verify object, tenant, and scope before deciding.

### 19.1. Specific action-policy structure

```yaml
resourceType: student_grade
owner: academic_data_team
tenantBoundary: strict
actions:
  grade.view:
    roles: [assigned_teacher, scoped_academic_officer]
    allowedFields: [course_id, assessment_id, score, feedback]
    relationshipRequired: assigned_class_or_approved_case
  grade.edit:
    roles: [assigned_teacher]
    allowedFields: [score, feedback]
    conditions:
      - inside_grading_window
      - expected_version_required
  grade.export:
    roles: [scoped_academic_officer]
    conditions:
      - specific_export_approval_when_risk_requires
      - purpose_and_recipient_validated
      - output_field_allowlist
  grade.delete:
    roles: []
    viaWorkflow: approved_lifecycle_process_only
defaultDecision: deny
policyOwner: academic_and_privacy_governance
reviewStatus: educational_example_pending_review
```

This is an academic sample, **not granting legal authority**. Declaring `roles: []` for `grade.delete` illustrates no direct delete via business APIs; if real workflows require deletion, design scoped, separately approved commands.

## 20. SQL: controlling view and edit at the data layer

In PostgreSQL, query predicates, Row-Level Security (RLS), column limits, and parameterized queries can work together. Never assume enabling RLS once automatically protects every API, export file, and service account.

### 20.1. Viewing exact record and tenant

```sql
-- Illustrative example: backend already verified teacher_id and tenant_id.
SELECT
    g.grade_id,
    g.course_id,
    g.assessment_id,
    g.score,
    g.feedback,
    g.version
FROM academic.grades AS g
JOIN academic.teacher_class_assignments AS a
  ON a.class_id = g.class_id
 AND a.tenant_id = g.tenant_id
WHERE g.grade_id = :requested_grade_id
  AND g.tenant_id = :authenticated_tenant_id
  AND a.teacher_id = :authenticated_teacher_id
  AND a.is_active = TRUE;
```

The `authenticated_*` variables must come from verified backend context and **active assignment decisions**. Never accept `tenant_id` or `teacher_id` directly from clients. This illustrative SQL checks only teacher–class relations; production must also check academic status, purpose, policies, processing restrictions, and field sensitivity.

### 20.2. Conditional editing and preventing version overwrites

```sql
-- Example: grade edit within window and valid assignment.
UPDATE academic.grades AS g
SET score = :approved_score,
    feedback = :approved_feedback,
    version = g.version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE g.grade_id = :requested_grade_id
  AND g.tenant_id = :authenticated_tenant_id
  AND g.version = :expected_version
  AND g.workflow_status = 'draft'
  AND EXISTS (
    SELECT 1
    FROM academic.teacher_class_assignments AS a
    WHERE a.tenant_id = g.tenant_id
      AND a.class_id = g.class_id
      AND a.teacher_id = :authenticated_teacher_id
      AND a.is_active = TRUE
  )
RETURNING grade_id, version;
```

**Allow updates only on approved columns**: never put `tenant_id`, `student_id`, `role`, or consent status into `SET` on a grade-edit endpoint. Zero rows returned may mean missing permission, stale version, or locked state; client responses should not disclose out-of-scope details.

### 20.3. Using RLS as a defense layer, not final verdict

```sql
-- Example PostgreSQL configuration; must test with real roles.
ALTER TABLE academic.grades ENABLE ROW LEVEL SECURITY;
ALTER TABLE academic.grades FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_grade_scope
ON academic.grades
USING (
  tenant_id = current_setting('app.authorized_tenant', true)
)
WITH CHECK (
  tenant_id = current_setting('app.authorized_tenant', true)
);
```

**Deployment warning:** custom session settings can be altered if connection privileges are designed carelessly; connection pools reuse sessions; superusers and `BYPASSRLS` roles bypass these restrictions. Policy creation requires proper DB roles/`GRANT`s, blocking arbitrary client tenant setting, negative testing, and permission governance across all query paths. This is solely an educational sample, not a complete production-hardened script.

## 21. TypeScript: action-based permission evaluator

The code models a backend policy for a **learner profile**. It demonstrates distinct conditions for **view, edit, export, and delete**; it does not determine lawful bases or all legal exceptions on its own.

```ts
type Action =
  | "profile.view"
  | "profile.edit"
  | "profile.export"
  | "profile.delete";

type Role =
  | "learner"
  | "support_agent"
  | "academic_officer"
  | "lifecycle_executor";

type Principal = {
  id: string;
  roles: readonly Role[];
  tenantIds: readonly string[];
  learnerId?: string;
  assignedCaseLearnerIds: readonly string[];
  isActive: boolean;
};

type StudentProfile = {
  id: string;
  learnerId: string;
  tenantId: string;
  restrictedForOrdinaryUse: boolean;
};

type ScopeApproval = {
  action: Action;
  resourceId: string;
  purposeId: string;
  recipientRef?: string;
  fieldScopeKey: string;
  requesterId: string;
  reviewerId: string;
  expiresAtMs: number;
  status: "approved" | "pending" | "revoked";
};

type RequestScope = {
  action: Action;
  purposeId: string;
  requestedFields: readonly string[];
  recipientRef?: string;
  approval?: ScopeApproval;
};

type Decision =
  | { allow: true; reason: "scoped_grant" }
  | { allow: false; reason: string };

function hasRole(p: Principal, role: Role): boolean {
  return p.roles.includes(role);
}

function fieldKey(fields: readonly string[]): string {
  return [...new Set(fields)].sort().join("|");
}

function fieldsAllowed(
  requested: readonly string[],
  allowlist: readonly string[],
): boolean {
  return requested.length > 0 &&
    requested.every((f) => allowlist.includes(f)) &&
    new Set(requested).size === requested.length;
}

function approvalMatches(
  p: Principal,
  profile: StudentProfile,
  req: RequestScope,
  nowMs: number,
): boolean {
  const approval = req.approval;
  return !!approval &&
    approval.status === "approved" &&
    approval.action === req.action &&
    approval.resourceId === profile.id &&
    approval.purposeId === req.purposeId &&
    approval.recipientRef === req.recipientRef &&
    approval.fieldScopeKey === fieldKey(req.requestedFields) &&
    approval.requesterId === p.id &&
    approval.reviewerId !== p.id &&
    nowMs < approval.expiresAtMs;
}

function authorizeProfile(
  p: Principal,
  profile: StudentProfile,
  req: RequestScope,
  nowMs: number,
): Decision {
  if (!p.isActive) return { allow: false, reason: "inactive_actor" };
  if (!p.tenantIds.includes(profile.tenantId)) {
    return { allow: false, reason: "cross_tenant" };
  }

  // Simple example: a restricted record is routed only
  // to specialized workflows, blocking ordinary access.
  if (profile.restrictedForOrdinaryUse) {
    return { allow: false, reason: "restricted_record" };
  }

  const ownsProfile =
    hasRole(p, "learner") && p.learnerId === profile.learnerId;
  const assignedSupport =
    hasRole(p, "support_agent") &&
    p.assignedCaseLearnerIds.includes(profile.learnerId);

  switch (req.action) {
    case "profile.view": {
      const allowed = ownsProfile && req.purposeId === "account_self_service"
        ? ["displayName", "contactEmail", "contactPhone"]
        : assignedSupport && req.purposeId === "support_case"
        ? ["displayName", "contactEmail"]
        : hasRole(p, "academic_officer") &&
          req.purposeId === "course_administration"
        ? ["displayName", "enrollmentStatus"]
        : [];
      return fieldsAllowed(req.requestedFields, allowed)
        ? { allow: true, reason: "scoped_grant" }
        : { allow: false, reason: "view_scope_denied" };
    }

    case "profile.edit": {
      const allowed = ownsProfile
        ? ["displayName"]
        : assignedSupport
        ? ["displayName"]
        : [];
      return fieldsAllowed(req.requestedFields, allowed) &&
          (ownsProfile && req.purposeId === "account_self_service" ||
           assignedSupport && req.purposeId === "support_case")
        ? { allow: true, reason: "scoped_grant" }
        : { allow: false, reason: "edit_scope_denied" };
    }

    case "profile.export":
      return hasRole(p, "academic_officer") &&
        req.purposeId === "approved_academic_export" &&
        !!req.recipientRef &&
        fieldsAllowed(
          req.requestedFields,
          ["displayName", "enrollmentStatus"],
        ) &&
        approvalMatches(p, profile, req, nowMs)
        ? { allow: true, reason: "scoped_grant" }
        : { allow: false, reason: "export_scope_denied" };

    case "profile.delete":
      return hasRole(p, "lifecycle_executor") &&
        req.purposeId === "approved_erasure_execution" &&
        req.requestedFields.length === 0 &&
        approvalMatches(p, profile, req, nowMs)
        ? { allow: true, reason: "scoped_grant" }
        : { allow: false, reason: "delete_scope_denied" };
  }
}
```

### 21.1. Limitations and remaining work

- `Principal`, `StudentProfile`, and `ScopeApproval` must be **supplied by trusted backend/services**. Real systems need anti-tampering, signatures or registry storage, replay protection, and job/batch binding.
- This function models only part of record permissions. It **does not check purpose lawfulness, recipient relationships, consent status, age conditions, or statutory requirements**; a dedicated processing-eligibility gate is needed.
- Staff holding multiple roles must never combine rights like "role A views X, role B exports" to export X. Checks enforce **atomic actions and scopes**.
- For `profile.view`, the example ties each role and relationship to a specific purpose, yet production must also **prove purpose genuinely comes from an approved business workflow**; never let clients pick a valid purpose to bypass. Enforce that binding inside the PDP.
- `restrictedForOrdinaryUse` illustrates denying routine access. DSARs or statutory duties with valid exceptions must use evaluated specialized workflows rather than lifting limits blindly.
- Bulk exports must approve the **entire record set and hash/scope**; approving one profile does not authorize exporting the entire tenant.
- Returning "policy allow" is **not** a license to generate files or delete data if running jobs face altered states, revoked approvals, or updated records. Workers must re-check.

## 22. TypeScript testing: verifying real action separation

These tests illustrate logic verification; they do not replace API, database, and background job integration tests.

```ts
import { describe, expect, it } from "vitest";

const learner: Principal = {
  id: "actor-learner",
  roles: ["learner"],
  tenantIds: ["tenant-A"],
  learnerId: "learner-101",
  assignedCaseLearnerIds: [],
  isActive: true,
};

const support: Principal = {
  id: "actor-support",
  roles: ["support_agent"],
  tenantIds: ["tenant-A"],
  assignedCaseLearnerIds: ["learner-101"],
  isActive: true,
};

const officer: Principal = {
  id: "actor-officer",
  roles: ["academic_officer"],
  tenantIds: ["tenant-A"],
  assignedCaseLearnerIds: [],
  isActive: true,
};

const profile: StudentProfile = {
  id: "profile-101",
  learnerId: "learner-101",
  tenantId: "tenant-A",
  restrictedForOrdinaryUse: false,
};

const nowMs = 1900000000000;

describe("action-level profile authorization", () => {
  it("lets a learner view selected fields of their own profile", () => {
    expect(authorizeProfile(learner, profile, {
      action: "profile.view",
      purposeId: "account_self_service",
      requestedFields: ["displayName", "contactEmail"],
    }, nowMs)).toMatchObject({ allow: true });
  });

  it("does not let a learner borrow another role's purpose", () => {
    expect(authorizeProfile(learner, profile, {
      action: "profile.view",
      purposeId: "support_case",
      requestedFields: ["displayName"],
    }, nowMs)).toMatchObject({ allow: false });
  });

  it("does not let view privilege turn into export privilege", () => {
    expect(authorizeProfile(learner, profile, {
      action: "profile.export",
      purposeId: "approved_academic_export",
      requestedFields: ["displayName"],
      recipientRef: "academic-team",
    }, nowMs)).toMatchObject({ allow: false });
  });

  it("denies editing sensitive or unrelated fields", () => {
    expect(authorizeProfile(learner, profile, {
      action: "profile.edit",
      purposeId: "account_self_service",
      requestedFields: ["displayName", "grade"],
    }, nowMs)).toMatchObject({ allow: false });
  });

  it("requires a ticket relationship for support viewing", () => {
    const unassigned: Principal = {
      ...support,
      assignedCaseLearnerIds: [],
    };
    expect(authorizeProfile(unassigned, profile, {
      action: "profile.view",
      purposeId: "support_case",
      requestedFields: ["contactEmail"],
    }, nowMs)).toMatchObject({ allow: false });
  });

  it("denies cross-tenant view despite a valid role", () => {
    expect(authorizeProfile(officer, {
      ...profile,
      tenantId: "tenant-B",
    }, {
      action: "profile.view",
      purposeId: "course_administration",
      requestedFields: ["displayName"],
    }, nowMs)).toMatchObject({ allow: false });
  });

  it("does not export without an approved bound scope", () => {
    expect(authorizeProfile(officer, profile, {
      action: "profile.export",
      purposeId: "approved_academic_export",
      requestedFields: ["displayName"],
      recipientRef: "academic-team",
    }, nowMs)).toMatchObject({ allow: false });
  });

  it("allows only an approved export with exact fields", () => {
    const approval: ScopeApproval = {
      action: "profile.export",
      resourceId: profile.id,
      purposeId: "approved_academic_export",
      recipientRef: "academic-team",
      fieldScopeKey: "displayName",
      requesterId: officer.id,
      reviewerId: "different-authorized-reviewer",
      expiresAtMs: nowMs + 60000,
      status: "approved",
    };
    expect(authorizeProfile(officer, profile, {
      action: "profile.export",
      purposeId: "approved_academic_export",
      requestedFields: ["displayName"],
      recipientRef: "academic-team",
      approval,
    }, nowMs)).toMatchObject({ allow: true });

    expect(authorizeProfile(officer, profile, {
      action: "profile.export",
      purposeId: "approved_academic_export",
      requestedFields: ["displayName", "contactPhone"],
      recipientRef: "academic-team",
      approval,
    }, nowMs)).toMatchObject({ allow: false });
  });

  it("does not grant direct deletion to support staff", () => {
    expect(authorizeProfile(support, profile, {
      action: "profile.delete",
      purposeId: "approved_erasure_execution",
      requestedFields: [],
    }, nowMs)).toMatchObject({ allow: false });
  });

  it("denies ordinary use of a restricted record", () => {
    expect(authorizeProfile(learner, {
      ...profile,
      restrictedForOrdinaryUse: true,
    }, {
      action: "profile.view",
      purposeId: "account_self_service",
      requestedFields: ["displayName"],
    }, nowMs)).toMatchObject({ allow: false });
  });
});
```

**These tests must not be assumed to have executed**, as this is an instructional guide. In real projects, use actual types, policies, and fixtures; also test *authorization context spoofing*, expired permissions, requester matching reviewer, concurrent updates, returned payloads, and export paths outside the main API.

## 23. Export workflow: enqueued jobs do not inherit permissions forever

Exports are typically asynchronous. If a request is approved at 09:00, the requester loses access or the purpose is suspended at 09:10, the worker running at 09:20 **must not treat the stale token/approval as a permanent license**.

### 23.1. Recommended steps

1. **Create request:** authorized person proposes scope, reason, purpose, recipient, duration.
2. **Scope validation:** backend resolves tenant, record set, data/fields, volume, and processing conditions.
3. **Risk-based approval:** approve if policy requires; lock scope, recipient, descriptor checksum/hash, and expiry.
4. **Queue metadata only:** never stuff personal profile lists into queue payloads.
5. **Pre-execution re-check:** worker verifies request validity, permissions, purpose, restrictions, recipient, and scope.
6. **Extraction with projection:** only approved fields, records, and timeframes; guard against limit bypasses via pagination.
7. **File protection:** encrypt at rest/in transit, set TTL, object-specific access rights, and valid formatting.
8. **Download authorization:** endpoint issues links only after verifying downloader, job owner, and expiry.
9. **Evidence:** log record count, schema/field list, scope, recipient, policy, status—without logging full data.
10. **Cleanup/retention:** delete temp files and links on schedule; coordinate with recipients on downloaded copies per accountability.

```mermaid
flowchart TD
    A["Export Request"] --> B{"Action + Object + Purpose Gate"}
    B -->|"Deny"| X["Deny, no file created"]
    B -->|"Conditional Allow"| C["Lock scope and approve by risk"]
    C --> D["Queue job ID, scope reference, policy version"]
    D --> E{"Worker recheck + recipient + rights state"}
    E -->|"No longer valid"| F["Cancel job and log minimal status"]
    E -->|"Valid"| G["Query allowlisted fields/rows"]
    G --> H["Encrypted temporary object, expiry"]
    H --> I{"User authorized to download, link valid?"}
    I -->|"No"| F
    I -->|"Yes"| J["Provide bounded download"]
    J --> K["Audit + cleanup + recipient reconciliation"]
```

### 23.2. File export traps

- **CSV formula injection:** personal data starting with `=`, `+`, `-`, `@` can be evaluated as formulas by spreadsheets. Encode/escape properly for the target format and assess spreadsheet behavior, not just HTML escaping.
- **File leaks via URLs:** public links, overly long TTLs, or guessable IDs.
- **Email attachments:** sending plaintext attachments instead of controlled authenticated download channels.
- **Missing re-check:** departing employee still downloads completed job files.
- **Excess export:** a `limit=all` parameter or pagination loop exceeds caps.
- **Lost field scope:** query uses allowlist yet serializer includes the whole base object.
- **Nested data:** exporting group-work files containing others' content.
- **Over-auditing:** logging entire CSVs "to prove transmission".
- **Assuming link revocation deletes files:** downloaded copies can persist externally.

**Subject rights copy exports** and **department list exports** need different policies: recipients, purposes, data categories, and verification levels differ.

## 24. Deleting via *saga* and data graph, not directly from UI

Once an erasure request or purpose termination is approved, execution often spans multiple systems. Engineering should build a **lifecycle orchestrator** and a **deletion graph** rather than granting `DELETE *` to an account.

```mermaid
flowchart TD
    U["Subject or valid source submits request"] --> V["Verify identity/authority"]
    V --> S["Review scope, purpose, retention obligations"]
    S --> A{"Valid processing decision?"}
    A -->|"Not yet"| P["Pending / clarification / explained exception"]
    A -->|"Yes"| CMD["Sign scope-bounded command + version"]
    CMD --> DB["Source DB"]
    CMD --> CACHE["Cache / Search Index"]
    CMD --> EV["Events / DLQ / Replay Control"]
    CMD --> WH["Warehouse / Feature Store"]
    CMD --> VEN["Processors / Vendors"]
    CMD --> BK["Backup / Restore Reapply"]
    DB --> REC["Reconciliation"]
    CACHE --> REC
    EV --> REC
    WH --> REC
    VEN --> REC
    BK --> REC
    REC --> DONE{"All in-scope destinations processed?"}
    DONE -->|"No"| RETRY["Partial / retry / owner error handling"]
    DONE -->|"Yes"| OUT["Notify scoped completion"]
```

### 24.1. Separating three potentially conflicting rights

| Permission | Role | Evidence |
| --- | --- | --- |
| Review scope and exceptions | Authorized privacy/legal/data owner | Conditions, data map, review reference |
| Execute processing command | Lifecycle service scoped per store | Scope token, idempotency, per-destination state |
| Verify completion | Reconciliation/quality reviewer | Ack/verification, exception list, timestamp |

Not every case requires two human signatures; control strength depends on risk and law. However, **a "Delete everything" button lacking scope and conditions** is an anti-pattern.

### 24.2. Special failure modes

- Deleting only the source table while caches/search remain.
- Failing to locate pseudonymous records in the warehouse.
- Vendor merely acknowledges **receipt** of request without confirming execution.
- Old events/replays recreate deleted or restricted records.
- Snapshot restores resurrect data.
- Bulk delete tasks share tokens with export tasks.
- Delete commands contain wildcard tenants or omit `WHERE` predicates.
- Worker deletes data partially subject to retention obligations due to unclassified scope.
- Data subject receives "erased" notice while only enqueued.

**Tombstones, soft deletes, backup lifecycles, and cryptographic erasure** may suit specific architectures, yet each requires assessing effectiveness, applicable law, limitations, and evidence. Never declare deletion complete everywhere merely because one technique ran.

## 25. Bulk edit and bulk delete: lock scope before running

Permission on one object does not automatically scale to a **list of objects**. Import/export/update workflows can affect dozens to millions of records.

### 25.1. Rules for bulk operations

- **Never check only the first record.** Every ID must belong to the permitted set.
- Selection queries must constrain tenant, purpose, fields, and business conditions.
- Lock batch scope or reference source versions so lists cannot alter post-approval.
- Limit batch size, rate, count, and execution time by risk.
- Include halt controls and re-verify permissions per chunk or per record.
- Distinguish **atomic** vs **partial** execution and report outcomes clearly.
- Use idempotency keys and versions to prevent duplicate runs corrupting state.
- Log success/failure counts without logging sensitive contents.
- Background exports or deletions must block **cross-tenant mixing** even if submitted IDs span multiple schools.

### 25.2. Testing tricky cases

Input contains 100 IDs: 99 belong to School A, one belongs to School B. User can export School A. If the worker skips B and continues, evaluate whether record counts **leak B's existence**; if failing the whole batch, ensure safe messaging. Never check `tenantId` only on the outer wrapper while running unfiltered ID lists in the query.

## 26. Service-to-service, queues, and machine permissions

Service accounts can be riskier than human accounts because they often hold broad read access and bypass UI constraints.

| Component | Right-sized access | Anti-pattern |
| --- | --- | --- |
| Notification Worker | Reads only contacts and templates for approved notices | Reads scores, tickets, and health history |
| Grade Service | Reads/edits class grades per business workflow | Lets any service update grades |
| Analytics Extractor | Reads allowlisted columns, tenant, purpose | CDC of every column to warehouse |
| Export Worker | Executes approved jobs with scope/expiry | Holds perpetual full-DB export token |
| Lifecycle Worker | Processes scoped erasure commands | Standing `DROP/DELETE` across entire schema |
| Search Indexer | Only display-permitted fields | Indexes private fields for search convenience |
| Audit Service | Minimal append-only audit | Business services able to delete/edit audits |
| Backup/Restore Worker | Administers snapshots per runbook | Uses backup account to browse arbitrary data |

### 26.1. Never blindly trust queue messages

An `ExportApproved` message can be forged, replayed, or expired. Workers must verify **trusted source, job ID, signature/registry state, policy version, scope, and freshness**; if a token is revoked, do not keep trusting a past JWT.

**Never embed full personal data table rows in queues** just to run exports; prefer metadata/job references and controlled source queries at processing time.

## 27. Data warehouses, notebooks, BI, and analytics APIs

A "read-only" warehouse role can still **export all data via SELECT queries**, notebooks, BI extracts, or cloud connectors. Thus, dashboard view permissions **are insufficient** to govern export capabilities.

Layers to inspect:

- Restrict access to purpose-specific datamarts rather than granting `SELECT` on the raw warehouse.
- Enforce RLS and column masking on query APIs, extracts, and materialized views.
- Block drill-downs from aggregate figures to personal records without sufficient rights.
- Control small-group disclosure and repeated/differential queries.
- Separate model-building accounts from dashboard-viewing accounts.
- Apply proper environments, folders, tokens, and egress policies to notebooks.
- Govern file exports/clipboards/API shares separately.
- Pseudonymized data still needs permissions and retention; ID crosswalks require special privileges.
- Feature stores and model outputs can be person-linked; never assume they are anonymous.

### 27.1. Practical check

"Analysts can view the average score dashboard—can they download raw scores?"

**Never infer from dashboard access.** Determine task, recipient, purpose, row-level entitlement, and data tier. If the goal is merely tracking trends, permit protected **aggregate metrics** rather than personal records.

## 28. Vendors, suppliers, and recipient boundaries

Someone allowed to view data internally **does not automatically have permission to send it to vendors** via APIs, email, or AI tools.

Scenarios requiring independent review:

- Sending class rosters to an exam proctoring provider.
- Exporting certificate data for partner verification.
- Forwarding support tickets containing learner info to an external SaaS.
- Shipping PII-bearing logs/traces to cloud monitoring.
- Sending learner features or personal prompts to an AI vendor.
- Syncing CRM for marketing.
- Exporting data across regions/clouds and new processing locations.

**Party roles** (controller/processor) and sharing/transfer conditions under applicable law must be determined. Internal export tokens never carry `share_to_external_recipient` automatically. DPAs and TLS do not replace valid purposes, data minimization, notices, or rights mechanisms.

### 28.1. Recipient-bound export contracts

An export requires: `purposeId`, `recipientRef`, `dataClassAllowlist`, `tenantScope`, `legalAssessmentRef`, `approvalRef` where needed, `retentionRef`, `downloadExpiry`, and `rightsCooperationRef`. Never allow users to swap recipient emails **after** file approval without revalidation.

## 29. Audits and monitoring must not become a new PII store

Across view, edit, export, and delete actions, audits support investigations and accountability. Yet audits create risk if they record full sensitive payloads.

### 29.1. Evidence fields to consider

| Audit field | Example | Note |
| --- | --- | --- |
| Actor/service reference | Verified staff or service ID | May still be personal data |
| Action | `profile.view`, `grade.edit`, `export.execute` | Stable ID |
| Resource reference | Scoped ID, data class | Avoid logging real national IDs if unneeded |
| Tenant/purpose | Policy scope label | Never take arbitrarily from client |
| Policy version | Active PDP/contract version | Explains allow/deny |
| Decision and reason class | Allow/Deny + reason code | Avoid leaking others' data |
| Approval/job reference | Workflow ID, reviewer | Access-controlled |
| Time and source | Timestamp, service, correlation ID | Never log tokens/secrets |
| Result | Row count, partial/completed status | Never log entire CSV/submissions |
| Retention rule | Audit retention cycle | Never "keep forever" by default |

### 29.2. Protecting audits

- Narrow audit read permissions; monitored actors cannot edit/delete evidence.
- Log denial events minimally to detect probing without spraying object data.
- Preserve integrity, synchronized clocks, and tamper protection.
- Distinguish system errors from unauthorized attempts; exclude personal data from exception traces.
- Apply retention per obligations/purposes and rights procedures for audits where applicable.
- Never conduct untransparent or out-of-purpose employee surveillance merely to boost security metrics.

**Audit = evidence of decisions and outcomes**, not a secret backup of all viewed/exported data.

## 30. Risk assessment: which permissions need stronger controls?

A qualitative matrix should consider: data categories, headcount, linkability, purpose, recipients, reversibility, vulnerable groups, and existing controls.

| Scenario | Impact on subjects | Control suggestion |
| --- | --- | --- |
| Support views email in assigned ticket | Contact disclosure if mis-scoped | Ticket relationship, projection, minimal audit |
| Instructor edits released grades | Loss of accuracy, academic fairness | Correction workflow, versioning, reviewer |
| Export 20,000 phone numbers | Broad disclosure and reuse | Separate export right, scope, approval/monitoring |
| Analyst joins data across two tenants | Unexpected cross-context linkage | Row policies, purpose, query/egress checks |
| Accidental deletion of grades or certificates | Academic/evidentiary harm | No direct delete; retention workflow |
| Export children's profiles to vendor | High sensitivity, recipient expansion | Enhanced safeguards and legal review |
| Break-glass reads entire DB | Privilege abuse or excess access | Just-in-time, reason, alerts, post-review |
| Deletion worker ignores state | Partial/wrong deletion or restore revival | Scope binding, reconciliation, backup controls |

**Risk scores never replace legal obligations.** Never grant out-of-purpose access merely because "leak probability is low"; satisfy mandatory conditions first.

## 31. Permission lifecycle management: grant, change, review, and revoke

A role fitting today may become inappropriate when staff switch teams, instructors finish classes, vendors exit contracts, or learners transfer schools.

```mermaid
flowchart TD
    A["Joiner / Role Change / Task Assigned"] --> B["Manager states task + data scope"]
    B --> C["Approval/Policy + appropriate training"]
    C --> D["Grant least privilege, expire as needed"]
    D --> E["Usage: every action checked"]
    E --> F["Access review / anomaly / purpose change"]
    F --> G{"Task, scope, and conditions still valid?"}
    G -->|"Yes"| E
    G -->|"No"| H["Revoke tokens, groups, sessions, pending jobs"]
    H --> I["Check exports, service accounts, and inherited rights"]
```

### 31.1. Preventing *privilege creep*

- Old permissions do not follow department transfers.
- Project-specific export approval rights do not turn permanent.
- Vendor API keys carry expiry and scope; offboarding revokes them.
- Machine accounts are not forgotten outside HR processes.
- Temporary incident permissions terminate on schedule.
- Periodically review **direct grants, nested roles, groups, DB grants, object buckets, and BI rights**.

Completing training does not grant data access without a task and approval. Conversely, require appropriate training for sensitive tasks where internal policy or regulations demand it.

## 32. Test matrix for view, edit, export, and delete permissions

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| AUTH-01 | Support views profile for valid ticket/tenant, email only | Permitted field returned, scoped audit |
| AUTH-02 | Support attempts viewing unrelated health field | Sensitive field omitted |
| AUTH-03 | Unassigned Support knows student ID | Denied at object level |
| AUTH-04 | Learner A changes URL ID to learner B | BOLA/IDOR blocked |
| AUTH-05 | User has teacher role yet not assigned to class | Cannot view/edit that class's grades |
| AUTH-06 | Class A instructor calls Tenant B API | Cross-tenant blocked in backend and query |
| AUTH-07 | UI hides Export button while endpoint callable directly | Backend denies BFLA |
| AUTH-08 | Viewer uses `format=csv` to pull full report | VIEW never converts into EXPORT |
| AUTH-09 | Viewer uses GraphQL nested field for sensitive content | Resolver/field guard blocks |
| AUTH-10 | API returns full payload while UI masks phone | Test catches network exposure |
| AUTH-11 | Email search reveals users in another tenant | Enumeration/side-channel prevented |
| AUTH-12 | Support has view rights yet calls `PATCH /grades` | Different EDIT action denied |
| AUTH-13 | Learner edits own permitted display name | Only approved field, exact subject |
| AUTH-14 | Profile update payload includes `role=admin` | Mass assignment blocked |
| AUTH-15 | Payload includes `tenantId=another` | Self-changing ownership blocked |
| AUTH-16 | Instructor edits grade after lock | Blocked or routed through correction workflow |
| AUTH-17 | Instructor edits grade with stale expected version | Lost update prevented, no overwrite |
| AUTH-18 | User with profile edit rights attempts toggling consent | Restricted to Consent Service/valid workflow |
| AUTH-19 | Role provisioning involves self-approval | Blocked where policy mandates separation |
| AUTH-20 | Analyst views aggregate metrics yet attempts raw export | Denied or routed to separate scope |
| AUTH-21 | CSV export exposes new sensitive schema field | Field allowlist blocks |
| AUTH-22 | Export for one tenant contains another tenant's ID in array | Full array checked, not just first ID |
| AUTH-23 | Export 10,000 records when permission cap is lower | Quota/risk gate enforced |
| AUTH-24 | Export approval expired | Worker and download deny |
| AUTH-25 | Export requester left company before job ran | Access revoked; job halts |
| AUTH-26 | File recipient differs from approved recipient | Post-approval recipient tampering blocked |
| AUTH-27 | Download link accessed past expiry or after revocation | New downloads denied |
| AUTH-28 | File downloaded, then system revokes link | Does not falsely claim downloaded copy vanished |
| AUTH-29 | CSV contains formula strings from free-text profile | Properly escaped/encoded per format and tested |
| AUTH-30 | Export file logged in plaintext to logs/tickets | Out-of-scope copies prevented |
| AUTH-31 | Learner requests download of own data | Scoped DSAR export for exact identity |
| AUTH-32 | Access request involves group work with third parties | Does not auto-export everyone's data |
| AUTH-33 | Parent requests child data without verified authority | Withheld, routed to appropriate verification |
| AUTH-34 | Support clicks "Delete account" | Initiates/coordinates request, never self-executes everywhere |
| AUTH-35 | Deleted from source DB while Search/BI still holds copy | Workflow not marked complete |
| AUTH-36 | Vendor merely acknowledged deletion request | Does not mark erasure complete |
| AUTH-37 | Partial deletion intersects distinct retention obligation | Evaluates conditions and retention exception |
| AUTH-38 | Soft-deleted record still read by ETL | Policy stops usage per scope |
| AUTH-39 | Old event replay resurrects deleted record | Prevented by rights/version checks |
| AUTH-40 | Snapshot restore predates rights decision | Permissions reapplied before serving |
| AUTH-41 | User holds obsolete export access via nested role | Access recertification detects |
| AUTH-42 | Break-glass privilege fails to expire | Alerted/revoked, reviewed per runbook |
| AUTH-43 | Service account uses full-DB privilege to send email | Least privilege/service identity review |
| AUTH-44 | Forged queue message claims `approval=true` | Worker verifies approval from trusted source |
| AUTH-45 | Policy editor can delete audit logs | Separation of duties blocks |
| AUTH-46 | User lacks consent for a related purpose | Processing gate ignores stale permission |
| AUTH-47 | Record restricted from processing while role still reads normally | Restriction gate blocks affected paths |
| AUTH-48 | Analyst joins pseudonymous data with crosswalk | No default joining rights |
| AUTH-49 | Aggregate report covers group of one | Disclosure guard prevents inferring individual |
| AUTH-50 | Approved bulk delete has ID list altered post-approval | Scope binding/version and re-check block |
| AUTH-51 | API uses unpredictable UUIDs without object-level checks | BOLA test still catches failure |
| AUTH-52 | Caller submits approved purpose ID from another unit | Backend rejects untrusted client context |
| AUTH-53 | Account holds VIEW and DELETE on two separate systems | Never combines into EXPORT on a third system |
| AUTH-54 | New authz schema misses updating legacy worker | Contract/tests catch privilege drift |
| AUTH-55 | DBA can read sensitive data outside tasks | Break-glass/privileged review, proper auditing |
| AUTH-56 | After IAM change, web and mobile receive differing rights | Consistent policy, no stale permission cache |
| AUTH-57 | Same action invoked via REST and GraphQL | Every entrypoint checks object/action/fields |
| AUTH-58 | Audit logs raw email, phone, and CSV | Audit minimization test fails |
| AUTH-59 | API returns 403 leaking cross-tenant user info | Safe error handling enforces zero disclosure |
| AUTH-60 | Unit tests pass while object-storage export is public | Integration/runtime tests block release |

**Testing conditions:** use synthetic/mock data, Tenants A/B, multi-class subjects, with/without permissions, expirations, consent/rights states, and export jobs. Each case requires expected *action-resource-field-tenant-purpose*, source permission state, and **evidence at enforcement points**. Never rely solely on UI or HTTP 200/403 status codes.

## 33. End-to-end case study: learning platform for three schools

### 33.1. Context

Platform A serves Schools X, Y, and Z. Components:

- `identity_service`: email, auth method, status;
- `learning_service`: enrollment, lessons, submissions;
- `grade_service`: scores, edit history;
- `certificate_service`: issued certificates;
- `support_crm`: tickets and contact data;
- `analytics_warehouse`: school-level reports;
- `export_worker` and object storage: downloadable files;
- `rights_orchestrator`: access and deletion requests;
- `backup_archive`: recovery snapshots.

Initially, Product granted a `school_manager` role to homeroom teachers and Support. This role could call `GET /students`, `PATCH /students`, `GET /students/export`, and `DELETE /students`. APIs checked only the role, ignoring school, class, tenant, or purpose.

### 33.2. Hypothetical incidents

1. Support staff in School X accidentally exported a list containing emails and grades from School Y as well.
2. A School Y instructor modified locked course grades without review.
3. An analyst downloaded raw CSVs and uploaded them to a marketing CRM.
4. A learner requested deletion; Support deleted the account while the warehouse kept the data.
5. Following a backup restore, a previously erased profile reappeared.
6. SRE granted an admin token without a TTL to a debug tool.

Each failure differs, yet shares one root cause: **a broad "manager" permission was treated as a license for every action on every object**.

### 33.3. Redesign

| Action | New policy | Verification |
| --- | --- | --- |
| View profile | Class/ticket relationship, tenant, field projection | No out-of-scope data leaked in JSON |
| Edit profile | Field allowlist, source of truth, version | Cannot edit role/consent/grade via profile endpoint |
| Edit grades | Teacher assignment, open workflow, reviewer if needed | Cannot self-edit released grades |
| Export roster | Separate action; recipient, purpose, volume, expiry | Job re-check and protected files |
| Subject gets copy | Dedicated DSAR workflow | Only entitled data, third-party handling |
| Delete account | Separate request/review/execute/verify rights | Data map + reconciliation |
| Warehouse | Purpose-bound aggregate datamart, export caps | No raw data reads when unpermitted |
| Infrastructure | JIT/break-glass for special tasks | Role/TTL/audit, post-review |

### 33.4. Pre-release acceptance criteria

QA must prove:

- Instructor X cannot touch Y's work, even by swapping URL IDs.
- Support receives only ticket-scoped fields and never sees health data.
- REST/GraphQL/BI endpoints enforce equivalent controls.
- Raw dataset exports never reuse VIEW rights; approvals bind exact scope/recipient.
- Download files are retrievable only by authorized recipients within TTL, then deleted per policy.
- No `SELECT *` on warehouse tables powering aggregate dashboards.
- Grade edits require valid version and authorized role; correction workflows exist.
- Deletion requests remain "in progress" while recipients/backups still have steps.
- Replays/restores never revive stale data or old permissions.
- Staff changing roles lose old permissions; service accounts are constrained.
- Minimal access event logs exist without sensitive payloads.
- Risk/legal/notice/approval records are verified against real activities.

**Business acceptance does not mean all legal obligations are proven.** Owners must assess relevant parts and document residual risks/open items.

## 34. Governance: owners and policy change management

| Role | What to decide/execute |
| --- | --- |
| Product Owner | Which tasks need view/edit/export/delete and why |
| Data Owner | Data categories, sources, fields, sensitivity, and limits |
| Privacy/Legal | Purpose, processing conditions, rights, statutory exceptions |
| IAM/Security | Roles/ABAC, least privilege, SoD, privileged access |
| Engineering | PEP/PDP, object checks, field projections, workflows |
| Data/BI | Warehouse, crosswalks, datamarts, aggregate/export scopes |
| SRE/Operations | Service identities, queues, backups, break-glass, restores |
| Support/DSAR | Verification, triage, status communication, escalation |
| QA | Test matrices, negative tests, regressions, runtime checks |
| Procurement/Vendor | Recipients, contracts, permissions, offboarding |
| Leadership | Resources and risk decisions within proper authority |

### 34.1. Policy change workflow

A request to "enable export for instructors" needs a **change request** detailing purpose, data, headcount, tenant, recipient, duration, risk assessment, and affected subjects. Reviews check not just the new role, but **all endpoints**, warehouses, SDKs, batches, and file outputs. Updating action catalogs, contracts, or role mappings requires updating tests and evidence.

### 34.2. Do not expand access for "speed"

When the goal is merely viewing completion counts, eliminate the permission need via an aggregate report instead of granting raw exports. **Removing permission needs is usually more effective than building complex approval workflows for unnecessary actions.**

## 35. SDLC implementation and evaluation workflow

```mermaid
flowchart TD
    A["Business need"] --> B["Classify data + action + tenant + purpose"]
    B --> C["Case-specific Legal/Privacy Review"]
    C --> D["RACI / Role+ABAC+ReBAC / SoD Design"]
    D --> E["PEP/PDP + Database + Job/Storage Controls"]
    E --> F["Unit + API + Object + Field + Workflow Tests"]
    F --> G{"Any bypass, missing evidence, or unhandled impact?"}
    G -->|"Yes"| H["Fix policy/code/scope; re-evaluate"]
    H --> D
    G -->|"No"| I["Release gate + approval"]
    I --> J["Safe canary + runtime verification"]
    J --> K["Access reviews + incident/rights feedback"]
    K --> B
```

### 35.1. Pre-merge gates

- New actions must declare corresponding resources, roles, tenants, and policies.
- New DTOs with sensitive fields require projections and tests.
- Export/file endpoints require separate authorization and copy lifecycles.
- Edits/deletions require owners, versions/approvals, and downstream impact checks.
- SQL/IAM/RLS/worker tokens require actor-accurate negative tests.
- Policy changes require versions, approvers, and revocation paths.
- Never use real data for testing unless conditions are met; prefer synthetic data.

### 35.2. Runtime verification

Inspect actual API payloads, DB grants, object storage ACLs, job worker behavior, file expirations, and audits. **Never treat "green unit tests" as sufficient evidence** if another endpoint leaks sensitive payloads or object storage allows public downloads.

## 36. Common anti-patterns

| Anti-pattern | Why risky | Improvement |
| --- | --- | --- |
| `isAdmin=true` for all actions | Maximizes blast radius | Action-specific permissions |
| VIEW ⇒ EXPORT | Exports create uncontrolled copies | Separate export gate/recipient/expiry |
| EDIT ⇒ DELETE | Editing and destruction differ in impact | Lifecycle workflows and SoD |
| Hide button instead of checking API | Direct endpoint calls bypass | Backend enforcement |
| Unpredictable UUIDs suffice | Doesn't solve BOLA | Object-level authorization |
| Check tenant in UI | Clients can tamper with requests | Resolve tenant in backend/DB |
| `PATCH` any field | Mass assignment and integrity loss | Field allowlists |
| "Read-only warehouse" = no export | `SELECT` can create copies | Export/output controls |
| Query under shared admin rights | Violates least privilege | Task-specific service identities |
| Approval unbound to scope | IDs/recipients swapped post-approval | Bound approvals + re-checks |
| File URLs live for months | Uncontrolled downloads | Short expiry, owner checks, cleanup |
| Deleting one DB finishes erasure | Leaves caches/warehouse/vendors | Deletion graph/reconciliation |
| Ignoring backups/replays | Data resurrects | Rights reapplication controls |
| Self-approving own export | Loses separation of duties | Independent reviewer per policy |
| `Consent=true` covers all actions | Consent doesn't grant staff access | Separate purpose + actor gates |
| Audits store full profile payloads | Creates secondary PII store | Minimal metadata and retention |
| Permanent privileged access | Misuse/compromise risk | JIT/expiration/access reviews |
| 403 returns full error object | Leaks data on deny | Safe error handling |
| "No user reports means safe" | Flaws go unnoticed | Negative tests and monitoring |
| Legal approval per single click | Slows operations, hard to run | Risk-tiering, policy automation where fitting |

## 37. Checklist for separating view, edit, export, and delete permissions

- [ ] Maintain **separate action catalogs** for VIEW, EDIT, EXPORT, DELETE, and other sensitive ops.
- [ ] Maintain data classification, tenant, object owner, field sensitivity, and purpose registry.
- [ ] Separate technical permissions from lawful processing conditions and applicable consent.
- [ ] Enforce **deny by default**, least privilege, and task-scoped grants.
- [ ] Apply RBAC for roles, ABAC for context, ReBAC for record relationships where needed.
- [ ] Every REST/GraphQL/BI/backend endpoint checks exact object/action/fields.
- [ ] Never rely on hidden buttons, UUIDs, or client-supplied tenant/purpose for access.
- [ ] VIEW APIs return only allowed fields, not frontend-only masking.
- [ ] Search/list/detail enforce anti-enumeration, cross-tenant, and sensitive-data checks.
- [ ] EDIT enforces field allowlists, source of truth, versioning, and correction workflows.
- [ ] Never let users modify role, tenant, owner, or consent via ordinary profile endpoints.
- [ ] EXPORT carries separate permission with clear source/purpose/recipient/field/row/volume/expiry.
- [ ] Export workers re-verify permissions at runtime, never trusting stale queue approvals.
- [ ] Download files carry object-specific access, retention, protection, and cleanup workflows.
- [ ] Output controls cover CSV/Excel/JSON/PDF, file sharing, and anti-formula-injection.
- [ ] Bulk actions check **every** record, never validating only the first ID.
- [ ] DSAR request, review, execute, and verify are distinct permissions/layers.
- [ ] DELETE/ERASURE handles legal conditions, retention, scope, and exceptions.
- [ ] Deletion graph covers sources, caches, indexes, warehouses, vendors, backups, and replays.
- [ ] Never declare deletion complete before scoped reconciliation confirms.
- [ ] Independent SoD/approval enforced for sufficiently risky tasks, blocking self-approval.
- [ ] JIT/break-glass follow runbooks, TTLs, justification, and post-use review.
- [ ] Service accounts, cron jobs, ETLs, queues, and DB roles follow least privilege.
- [ ] Analytics/AI/BI enforce purpose, field, and recipient permissions—not read-all by default.
- [ ] Vendor controls govern transfers and recipient purposes where relevant.
- [ ] Audits capture action, scope, actor, policy version, and outcome without duplicating PII payloads.
- [ ] Access review/revocation schedule covers role changes, offboarding, and contract ends.
- [ ] Tested BOLA, BFLA, IDOR, mass assignment, stale tokens, and cross-tenant scenarios.
- [ ] Tested runtime file exports, signed URLs, RLS, DB grants, and storage ACLs.
- [ ] Owners assigned for policies, releases, and remediating failed risks.
- [ ] Legal/Privacy reviews follow applicable frameworks; technical checks do not declare legal compliance.

## 38. Self-check questions

1. Why might staff permitted to view profiles still be barred from downloading a CSV of all profiles?
2. Distinguish the privacy impacts of VIEW, EDIT, EXPORT, and DELETE.
3. What differs between `profile.edit` and `grade.edit`?
4. Why does a subject's erasure request not immediately authorize running database DELETE?
5. How does BOLA differ from BFLA? Give one example of each.
6. Why don't unpredictable UUIDs replace object-level authorization?
7. Is an API safe if it only hides health fields in the frontend?
8. When an instructor switches classes, how should ABAC/ReBAC policies respond?
9. Does a JWT containing role `teacher` prove the instructor can edit all submissions?
10. Why check atomic action, tenant, and purpose simultaneously?
11. An export job was approved before the requester resigned; what must the worker check at runtime?
12. Once a download link is revoked, can you guarantee copies others downloaded vanished?
13. Should consent records be editable via a general profile-editing endpoint?
14. Which fields belong in audits without creating a new PII store?
15. Why doesn't RLS on one table protect export files and object storage data?
16. How might a table with pseudonymous IDs need separate permissions for its crosswalk?
17. Why must deletion workflows separate scope review, execution, and verification?
18. What does maker-checker accomplish, and when does risk warrant it?
19. Does step-up MFA make an invalid data-export purpose valid?
20. When retention rules require keeping some records, how should an erasure request be answered truthfully?
21. If the data warehouse still holds data after source deletion, who must reconcile?
22. Which parts of a policy must come from the backend without trusting the client?
23. How do you verify no authorization bypasses exist via GraphQL and workers?
24. Why might an action be allowed in staging yet denied in production?
25. How should permissions differ for two operations both labeled "Download" with different recipients/purposes?

## 39. Comprehensive practical exercise

A learning platform includes:

- `students_api` with `GET/PATCH/DELETE /students/:id`;
- `grades_api` with score history and certificates;
- `teacher_assignment_service` managing assigned classes;
- `support_crm` managing tickets;
- `analytics_warehouse` holding aggregate and raw progress/scores;
- `export_worker` writing CSV/PDF to object storage;
- `rights_orchestrator` receiving access/erasure requests;
- `backup_archive` holding snapshots.

Staff include: learners, teachers, Support, academic affairs, analysts, SREs, Privacy reviewers, and Data Owners. Three tenants exist: Schools X, Y, and Z. A Support agent in X was given `admin=true` and can export Y's roster. A teacher edited locked grades. A user deleted their account yet grades remain in the warehouse and CRM. Export workers reuse old approvals after staff change roles.

**Tasks:**

1. Build an **actor × action × resource × field × tenant × purpose** matrix for at least eight roles.
2. Separate `profile.view`, `profile.edit`, `grade.edit`, `export.aggregate`, `export.personal_rows`, `delete.request`, `delete.review`, `delete.execute`.
3. Diagram data flows identifying PEP, PDP, PIP, and PAP points, plus trusted attribute sources.
4. Design an API returning Support profiles containing only **minimal fields** given a verified ticket.
5. Write a SQL query to view grades by assignment and tenant, plus an update query with expected version.
6. Design an export workflow with scope-bound approvals, pre-execution re-checks, and TTL-limited downloads.
7. Design a deletion graph covering sources, caches, warehouse, feature store, CRM, and backups; specify partial states.
8. Build tests for BOLA/BFLA, field tampering, mass assignment, cross-tenant, bulk export, and stale jobs.
9. Write at least **15 negative test cases** with expected denials and backend evidence.
10. Analyze a scenario where marketing consent is withdrawn while certificates remain under valid retention conditions.
11. Propose JIT/break-glass permissions for SREs during restores without opening profile contents by default.
12. Design a payload-free audit schema with policy version and scope.
13. Describe how to run access reviews and revocations upon role changes and vendor exits.
14. Identify tasks needing SoD/independent approval and justify via impact on subjects.
15. Choose which tests run in CI/CD vs integration environments or restore drills.

**Evaluation criteria:** A strong solution proves authorization by **atomic action, object, tenant, field, purpose, and condition**, defaults to deny, leaves no bypasses across jobs/DB/storage, and governs exports/deletions across lifecycles with accountable evidence.

## 40. Takeaways and references

- **View, edit, export, and delete are four distinct permissions.** Never infer a higher permission from a lower one.
- **Permissions must bind to data and context:** record, field, tenant, class, purpose, recipient, and current state.
- **Authentication is not authorization**; knowing an ID or holding a JWT does not grant object access.
- **Deny by default and enforce on the backend** across all paths: REST, GraphQL, SQL, BI, queues, exports, and storage.
- **Export permissions are separate** because files leave the system, duplicate easily, and resist revocation.
- **DELETE permissions are separate** because conditions, retention obligations, subjects, destinations, and evidence must be assessed; a DSAR request is not a DELETE privilege.
- **Maker-checker, JIT, and break-glass** are risk-based tools; they do not replace lawful basis or party accountability.
- **Consent and technical access differ**; both processing eligibility and actor authorization must hold.
- **Audits must prove accountability without creating a new PII store.**
- **Verification requires negative-path and runtime testing**, especially cross-tenant, BOLA/BFLA, stale jobs, bulk actions, downloads, and restores.

**Official sources and technical references:**

1. [Personal Data Protection Law No. 91/2025/QH15](https://congbao.chinhphu.vn/tai-ve-van-ban-so-91-2025-qh15-45578-57730?format=pdf) — notably Articles 4, 9, 18, 19, and 37.
2. [Decree 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) — guiding implementation of the Personal Data Protection Law; cross-reference relevant rules.
3. [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) — Articles 5, 6, 9, 12–23, 25, and 32.
4. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — least privilege, deny by default, permission checks on every request.
5. [OWASP API Security Top 10 — API1:2023 Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/) — object-level action authorization checks.
6. [OWASP Authorization Patterns Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Patterns_Cheat_Sheet.html) — PEP, PDP, PIP, PAP, and service-level enforcement.
7. [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — controls AC-3, AC-5, AC-6 on access enforcement, separation of duties, and least privilege.

This is a lesson and design guide, **not a legal determination for any specific system**. During implementation, cross-check applicable law, actual activities, party roles, data, subject rights, and approved procedures.

Final question for every endpoint and data processing task: **"Does this user or service need and hold permission to perform this exact action on these exact fields, exact record, exact tenant, exact purpose—at this exact moment—and do we have evidence every other path is blocked?"**
