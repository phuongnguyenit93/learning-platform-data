# Role-based access control

**Chapter:** Access and Authorization  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose definition and collection minimization through transparency, exercising rights, Privacy by Design, sharing governance, retention, deletion, and privacy impact assessment.

A learning platform serves individual learners (B2C) and enterprise programs (B2B). Product asks for enterprise admins to view learner progress reports, Support to assist with accounts, Finance to view transactions, and Data to measure course completion rates. Engineering creates four roles: `LEARNER`, `B2B_ADMIN`, `SUPPORT`, and `ANALYST`. For simplicity, each role is granted read access to the `learners` table with varying functional tiers.

One day, an admin at enterprise A accesses an employee's self-purchased B2C course history; Support sees AI assessment scores unrelated to a ticket; an analyst exports all emails alongside learning events to calculate completion rates. Every accessor holds a **valid role**. Has the system implemented "role-based access control" properly?

**Not enough.** **Role-Based Access Control (RBAC)** determines **which actions** a subject may perform based on **validly assigned roles**. However, to protect personal data, RBAC must be designed alongside **least privilege, need-to-know, purpose boundaries, record/tenant-level authorization, field restrictions, export controls, permission expiration, and real testing**. Holding the right role does not mean reading all data of that type.

> **Legal Boundary:** Technical roles inside a system are not **controller/processor** statuses, DPOs, or lawful bases. A properly enforced RBAC policy does not automatically make data collection, use, sharing, or retention lawful. Obligations regarding personal data, categories needing enhanced protection, processing bases, notices, subject rights, and PIA/DPIA must be determined by activity, organizational role, and applicable law. Permission tiers, durations, and LearnHub scenarios below are educational examples, not mandatory standards.

## 1. Learning Objectives

After this lesson, learners can:

1. Accurately describe **users, roles, permissions, resources, actions, sessions, and role assignments** in RBAC.
2. Distinguish **RBAC from ACL, ABAC, and ReBAC**, and understand when to combine policies instead of creating infinite roles.
3. Design **role catalogs and permission catalogs** from real tasks rather than just job titles.
4. Enforce **least privilege**, task restriction (**need-to-know**), **Separation of Duties (SoD)**, and permission constraints.
5. Identify **role explosion**, unintended permission inheritance, incorrect B2B/B2C grants, and API authorization flaws like BOLA/IDOR.
6. Build sufficiently narrow policies by **tenant, program, record, field, action, purpose, and time**.
7. Design permission lifecycles (**grant → approve → use → review → revoke**), including JIT and emergency access.
8. Author **data/permission contracts, authorization check pseudocode, test matrices, and release checklists** aligned with Privacy by Design.

## 2. What is RBAC?

RBAC manages access by **assigning permissions to roles**, then **assigning roles to subjects**. Subjects do not have to be human: they can be employees, learners, service accounts, or authenticated machine components.

Instead of directly granting individual permissions to every employee, we define:

- Role `SUPPORT_AGENT` holds `ticket.read_summary` and `enrollment.read_status`.
- Employee A is assigned role `SUPPORT_AGENT` for their job.
- When A performs an operation, the system checks whether the role contains the **required permission**.

However, in multi-customer systems, we must also check: **Is A assigned to this ticket? Does the record belong to the right program or requester? Are returned fields truly needed for the task?**

### Conceptual model

~~~mermaid
flowchart LR
    U["Subjects / Users"] --> UA["User-Role Assignment"]
    UA --> R["Roles"]
    R --> PA["Role-Permission Assignment"]
    PA --> P["Permissions"]
    P --> A["Action"]
    P --> O["Object / Resource"]
    U --> S["Session"]
    S --> AR["Active Roles"]
    AR --> R
    O --> C["Tenant, record, purpose, expiry constraints"]
    C --> X["Verifiable access decision"]
    A --> X
~~~

In standard RBAC models, **user-role assignment**, **permission-role assignment**, and **session/active roles** are foundational concepts. Constraints and hierarchies can be added. Not every system must implement one specific library or data representation; what matters is that **decisions are consistent, verifiable, and within scope**.

## 3. Six concepts to grasp before designing

| Concept | Meaning | LearnHub Example | Questions to clarify |
|---|---|---|---|
| **User/Subject** | Entity requesting access, human or service. | Support agent, enterprise admin, reminder service. | Is identity authenticated and still active? |
| **Role** | Set of permissions matching a task. | `SUPPORT_AGENT`, `COURSE_INSTRUCTOR`, `BILLING_VIEWER`. | Who grants it, for which task, under which scope? |
| **Permission** | Right to perform an action on a resource. | `enrollment.read_status`, `report.export_assigned`. | Is the permission too coarse, covering excess fields/records? |
| **Object/Resource** | Protected asset. | Ticket, learner, program, transaction, export file. | Who owns the record, which tenant, what classification? |
| **Session/Active role** | Session with activated roles for a task. | Support activates role to handle a ticket. | Are all roles needed simultaneously; do sensitive roles expire? |
| **Constraint** | Rule preventing invalid assignments/activations/grants. | Cannot self-approve own access; cannot view another tenant. | Who governs, checks, and revokes constraints? |

### Permissions are not arbitrary labels

A permission name like `CAN_VIEW_DATA` is too broad to express need. Naming by **action and object** is usually clearer: `learner.read_self_profile`, `ticket.read_assigned_summary`, `program_report.read_completion`, `program_report.export_approved_fields`.

Even so, long specific permission names **do not guarantee safety** if the backend does not enforce scope. `ticket.read_assigned_summary` must genuinely verify **the assigned ticket** and **summary fields**.

## 4. Authentication differs from authorization

**Authentication** answers "Who is making the request?".  
**Authorization** answers "Is that subject allowed to perform this operation on this specific resource in this context?".

| Check | Example | Must not infer |
|---|---|---|
| User logged in successfully. | Valid session. | User can view all profiles. |
| Account belongs to enterprise A. | Verified membership. | View all B2C courses or all employees of A. |
| Holds `SUPPORT_AGENT` role. | Permitted to use support features per task. | Read all tickets or alter exam scores. |
| MFA verified. | Increases identity assurance. | Has lawful basis to use data for a new purpose. |
| Token contains claim `role=ADMIN`. | Claim must be checked for trust and scope. | Access remains valid after revocation or tenant transfer. |

**A valid token whose permissions were revoked** can still pose risk if the system relies on stale permissions too long. Design token lifetimes, permission state checks, session revocation, and operational trade-offs commensurate with risk.

## 5. Least privilege: minimum necessary access

RBAC does not automatically ensure **least privilege**. One could define an `EVERY_EMPLOYEE` role reading every table; the system is still RBAC, yet permissions are wildly overbroad.

**Least privilege** limits actions a person/service may perform. **Need-to-know** limits data accessible per task. Both must work together:

| Task | Minimum permission | Minimum data | Permissions not granted by default |
|---|---|---|---|
| Restore course access. | `enrollment.read_status`. | Enrollment status, error code for relevant course. | Export all profiles, view answers, read other tickets. |
| Reconcile transaction. | `payment.read_transaction_status`. | Related transaction and status. | View academic scores, learner logs, or AI data. |
| Compute completion rate. | `report.read_aggregated_completion`. | Aggregates by program/term sufficient for purpose. | View identity mapping tables if unneeded. |
| Investigate login anomaly. | Incident-scoped log access. | Timestamps, security signals, relevant records. | Use logs for productivity scoring or marketing. |
| Manage classroom. | `course.manage_assigned`. | Authorized courses and enrolled learners. | Alter system settings or view other enterprises' data. |

**A "read-only" role can still be highly dangerous** if it permits reading millions of records, sensitive fields, or generating unrevocable exports.

## 6. Processing needs must align with purpose

In privacy protection, RBAC is a **technical access gate**, not the whole data processing decision.

For example, the same email table may serve:
- Login and account recovery.
- Service operation notifications.
- Optional marketing newsletters under applicable conditions.
- Exports to enterprise customers within evaluated scope.

These purposes may carry **different legal conditions, recipients, and choice states**. Never define an `EMAIL_READER` role and treat holders as free to use the email list for everything.

### Two decision gates

1. **Processing gate:** have purpose, legal basis, processing conditions, and recipients been determined under relevant law/relationships?
2. **Authorization gate:** are the subject, role, action, tenant, record, fields, and context within permitted access scope?

Both must be satisfied where applicable; having a `purpose_id` metadata field does not prove the processing gate was evaluated.

## 7. Design roles starting from tasks, not org charts

A common mistake is using only HR job titles: `ENGINEER`, `MANAGER`, `HR`, `ADMIN`. Each title may perform varying tasks with different access levels across projects.

### Role engineering process

1. **List real use cases:** course access support, content review, training report export, payment reconciliation, bug investigation.
2. **Identify actors and affected individuals:** learners, enterprise clients, staff, vendors.
3. **List actions:** read, create, update, delete, approve, export, share, manage roles.
4. **Separate resource types and field groups:** profiles, progress, exam scores, tickets, transactions, logs, AI outputs.
5. **Define scope:** tenant, program, record, owner, task, time.
6. **Group permissions around genuinely stable tasks**, avoiding "god mode" roles.
7. **Check conflicting duties**, self-granting/self-approval risks, and privileged rights.
8. **Assign owners, approvers, durations/review triggers** for each role/permission.
9. **Write tests and observe real behavior**, refining roles if deficient or overbroad.
10. **Review periodically and on product changes**, rather than keeping a static catalog.

### Preliminary role catalog example

| Role | Task | Proposed permissions | Accompanying conditions |
|---|---|---|---|
| `LEARNER` | Learn and manage own info. | View/edit allowed personal fields; access entitled courses. | Self-subject, course rights, active status. |
| `COURSE_INSTRUCTOR` | Manage assigned class. | Read class progress and grade task-related content. | Only assigned programs/classes and needed fields. |
| `B2B_PROGRAM_ADMIN` | Monitor enterprise program. | Evaluated progress reports. | Tenant + program + allowlist; export permission separate. |
| `SUPPORT_AGENT` | Resolve assigned tickets. | Read summary/status; escalate. | Active ticket, fields by request type. |
| `BILLING_SPECIALIST` | Reconcile/refund. | View assigned transaction statuses. | No automatic access to learning history or AI scores. |
| `DATA_ANALYST` | Analyze by purpose. | Access approved/aggregated datasets. | Clear purpose, source data, and retention limit. |
| `PRIVACY_REQUEST_OPERATOR` | Handle data subject requests. | Retrieve/coordinate relevant data. | Case scope, proper verification, audit, temporary rights. |
| `SECURITY_RESPONDER` | Investigate/recover incidents. | Logs and response rights per incident. | Incident scope, JIT/break-glass, post-review. |
| `ROLE_ADMIN` | Manage role assignments. | Grant/revoke certain roles within scope. | Cannot self-approve own sensitive permissions. |

**Roles are only a starting point.** Do not assume `DATA_ANALYST` can view all raw data, or `ROLE_ADMIN` can read learner account contents.

## 8. Permission granularity: coarse permissions cause leaks

Suppose a role holds permission `learner.read`. Endpoint `GET /learners/{id}` returns an object containing email, phone number, scores, tickets, payment history, and AI scores. Support only needs to check enrollment status yet receives the entire object.

### Sensible decomposition

- `learner.read_account_status` — account state.
- `enrollment.read_assigned_status` — status for assigned courses within scope.
- `assessment.read_result` — assessment results per reviewed feature.
- `ticket.read_assigned_summary` — relevant ticket portion.
- `billing.read_transaction_status` — transactions belonging to billing workflow.
- `analytics.read_aggregated` — aggregated figures.
- `export.create_program_report` — permission to generate exports, with separate conditions.

Splitting permissions does not mean creating one permission per character. Choose **granularity supporting tasks, authorization, testing, and governance**; highly variable cases can use attributes instead of multiplying roles endlessly.

### Distinguishing actions

| Action | Specific harms to consider |
|---|---|
| `READ` | Disclosing private info, inference, or out-of-purpose use. |
| `UPDATE` | Corrupting profiles, scores, or others' data. |
| `DELETE` | Losing valid data, impacting rights and retention duties. |
| `EXPORT` | Creating copies outside app access/retention boundaries. |
| `SHARE` | Changing recipients; may require separate review. |
| `APPROVE` | Enabling access or decisions affecting individuals. |
| `MANAGE_ROLES` | Expanding own/others' privileges; requires conflict checks. |

## 9. Authorization by record, tenant, and program

A `B2B_PROGRAM_ADMIN` role is a **permission type**; it does not determine **which program this admin manages**.

### Typical model

- Person A belongs to **Tenant A**, authorized to manage **Program P1**.
- Person B belongs to **Tenant B**, authorized to manage **Program P2**.
- Learner H has a course assigned by enterprise A and a self-purchased personal course.
- Admin A's report must use only **records belonging to P1/Tenant A** under evaluated processing conditions.

~~~mermaid
flowchart TD
    A["Authenticated B2B admin"] --> B{"Has B2B_PROGRAM_ADMIN role?"}
    B -->|"No"| DENY["Deny"]
    B -->|"Yes"| C["Fetch tenant/program scope from trusted source"]
    C --> D{"Request within authorized scope?"}
    D -->|"No"| DENY
    D -->|"Yes"| E["Filter records by program/tenant at backend"]
    E --> F["Apply field allowlist per report purpose"]
    F --> G{"Action is export?"}
    G -->|"Yes"| H["Check separate export permission + obligations"]
    G -->|"No"| I["Return minimal result"]
    H --> I
~~~

**Scope controls must be enforced on the backend and in queries/authorization**, not merely by hiding menus on the client. A URL containing `tenant_id=A` sent by the client does not prove authorization for Tenant A.

## 10. Field-level authorization and response allowlists

Personal data can span multiple protection tiers within a single record. Someone permitted to view a course title is not necessarily permitted to view ticket contents or verification IDs.

| Field group | Examples | Groups potentially needing it when activity fits |
|---|---|---|
| Public course content. | Published course name, description. | Learners/visitors within published scope. |
| Account status. | Account status, course access entitlement. | Learner themselves, Support per ticket. |
| Assigned learning progress. | Assigned courses, completion status. | Learner, instructor, and authorized B2B admin per program. |
| Assessment details. | Answers, detailed scores. | Assigned grading roles when needed and permitted. |
| Billing data. | Transaction info and payment status. | Billing/Finance per business workflow. |
| Sensitive support text. | Request contents, private attachments. | Case-assigned Support, appropriate specialized contacts. |
| Authentication/security data. | Tokens, security logs, alerts. | Security services/staff per function; secret tokens never arbitrarily returned. |
| AI-derived profile. | Dropout risk score, inferred labels. | Evaluated activities/recipients only; never auto-routed to HR. |

**Never serialize full entities and hide columns in the UI.** APIs should use task-specific DTOs/allowlists and check authorization before fetching data or returning results.

## 11. Role hierarchy: inheritance must be intentional

Some RBAC models support **hierarchy**: higher-level roles inherit permissions from other roles. For example, `LEARNING_MANAGER` inherits course management permissions from `COURSE_INSTRUCTOR`.

Benefit: reduces configuration duplication. Hazard: a "superior" role **accidentally inherits sensitive permissions** unneeded for its job.

| Configuration | Risk | Design direction |
|---|---|---|
| `ADMIN` inherits all business roles. | Simultaneous access to accounts, scores, billing, logs, and sensitive data. | Separate system admin roles from content-viewing rights. |
| `B2B_MANAGER` inherits `B2C_SUPPORT`. | Blends enterprise scope with personal profiles. | Prevent cross-purpose/cross-tenant inheritance when unneeded. |
| `SECURITY_RESPONDER` inherits `DATA_ANALYST`. | Uses incident logs for out-of-purpose behavioral analytics. | Separate roles; JIT for exceptional permissions. |
| Team manager role inherits every member's permissions. | Managers view data outside their task scope. | People management differs from reading all records. |

**Never assume higher job rank equals access to everything.** Hierarchy must be treated as a **technical inheritance mechanism**, with an owner, testing, and context bounds.

## 12. Separation of Duties (SoD): separating conflicting tasks

**Separation of Duties** prevents one person or session from requesting, self-approving, and executing sensitive operations without independent oversight.

### Two illustrative forms

- **Static SoD:** two conflicting roles **cannot both be assigned to the same subject** in the applicable context. For example, someone holding `PAYMENT_REQUESTER` cannot simultaneously hold `PAYMENT_APPROVER` for the same workflow if policy requires separation.
- **Dynamic SoD:** a subject may hold multiple roles yet **cannot simultaneously activate or execute two conflicting steps in the same transaction/session**. For instance, someone authorized for multiple roles cannot self-approve a transaction they initiated.

| Workflow | Conflict to prevent |
|---|---|
| Granting sensitive data access. | One individual requests, approves, and grants access when independence is required. |
| Payments/refunds. | One person creates and approves a refund for their own request. |
| Policy changes. | Policy author removes all access constraints without review. |
| Incident recovery. | Someone alters audit records to conceal their actions. |
| Rights-request data extraction. | Handler arbitrarily returns third-party data outside scope. |

**SoD does not mean every action needs two approvers.** Separation levels depend on consequences, systems, regulations, and operational efficiency. Overly rigid SoD can slow incident response or subject rights; controlled emergency mechanisms are needed.

## 13. Role explosion and how to solve it

Creating roles for every combination of **title × tenant × program × school × region × purpose** causes role counts to explode: hard to understand, hard to review, and error-prone.

Examples:
- `B2B_ADMIN_A_PROGRAM1`
- `B2B_ADMIN_A_PROGRAM2`
- `B2B_ADMIN_B_PROGRAM1`
- `SUPPORT_TENANT_A_TICKET_204`
- `SUPPORT_TENANT_A_TICKET_205`

### More stable design approach

Keep roles at the **task/action** level; apply **attributes and relationships** to bind scope:

> `role=B2B_PROGRAM_ADMIN` + `tenant=A` + `authorized_programs=[P1,P2]` + `action=report.read_completion` + `data_fields=approved_allowlist`.

**Do not replace permission checks with role-naming conventions**; require trusted attribute sources, conflict-resolution policies, and tests.

### When are granular roles still sensible?

A specialized role like `IDENTITY_VERIFICATION_OPERATOR` makes sense when the task is stable, high-risk, and carries dedicated controls. Per-ticket or per-record roles, however, are unmanageable via static catalogs; use **scope or relationships** instead.

## 14. Combining RBAC with ABAC and ReBAC

RBAC answers **action sets by role**. Many systems also need:

- **ABAC (Attribute-Based Access Control):** checks attributes of actor, resource, action, environment—such as tenant, classification, permission state, purpose, or timestamp.
- **ReBAC (Relationship-Based Access Control):** checks relationships between actor and resource—such as assigned to ticket, authorized for program, owner of document.
- **ACL (Access Control List):** list of actors/groups permitted on a specific resource—fitting certain document-sharing scenarios.

| Requirement | Pure RBAC | Practical combination |
|---|---|---|
| Support views only assigned tickets. | `SUPPORT_AGENT` grants general ticket viewing. | Role + `assigned_agent` relationship + ticket state. |
| B2B admin views only authorized programs. | `B2B_PROGRAM_ADMIN` grants reporting rights. | Role + tenant/program authorization + row filter. |
| Analyst views de-identified aggregates. | `DATA_ANALYST` can run reports. | Role + approved dataset/purpose + field limits. |
| Engineer views logs only during incidents. | `INCIDENT_RESPONDER` grants security features. | Role + incident scope + JIT/expiry + audit. |
| User shares a private document. | `USER` role can share. | Document ACL/ReBAC + privacy policies and org rights. |

**No single approach fits every system.** Model complexity should match need, risk, and verifiability. Hybrid models are more expressive yet easier to misconfigure; test business boundaries thoroughly.

## 15. Session-based permissions: activating roles only when needed

An employee may hold multiple roles due to dual duties yet does not need all of them active simultaneously.

### Example

Employee E holds both `DATA_ANALYST` for reporting and participates in on-call incidents as `SECURITY_RESPONDER`. A design can require E to **activate on-call privileges** for a specific incident, rather than every routine BI query carrying security permissions.

Benefits:
- Reduces blast radius if an account is compromised.
- Prevents accidental misuse during daily work.
- Creates clear **purpose/shift** trails.
- Combines naturally with JIT and SoD where risky.

**Note the distinction**: switching roles only in the UI is insufficient if tokens/APIs/sessions still carry all legacy permissions; check where authorization is actually decided and sync changes.

## 16. Provisioning lifecycle: Joiner, Mover, Leaver

An assigned role may be right today and inappropriate after an employee changes jobs or projects.

~~~mermaid
flowchart TD
    A["Joiner: identity + task roles"] --> B["Request access with scope/Owner"]
    B --> C["Approve per authority and SoD"]
    C --> D["Assign role + conditions + expiry"]
    D --> E["Controlled use, minimal audit"]
    E --> F{"Task or risk changed?"}
    F -->|"No"| G["Periodic access review"]
    G --> E
    F -->|"Mover"| H["Revoke old access, grant new access"]
    H --> C
    F -->|"Leaver or need ended"| I["Revoke roles, tokens, sessions, delegated access"]
    I --> J["Verify systems/BI/vendors reflect change"]
~~~

### Scenarios requiring review

- Employee moves from Billing to Support yet retains transaction export rights.
- B2B admin changes programs or leaves the enterprise.
- Engineer finishes a project while test service tokens retain production access.
- DPO/Privacy request operator temporarily handles a case and keeps out-of-case read access.
- Employee's access is suspended while long-lived caches or tokens can still call APIs.

**Do not merely remove the role from the IAM screen**: check tokens, nested groups, direct grants, sessions, exported data, and downstream services where relevant.

## 17. Access requests and accountable approval

A role provisioning workflow should not be just a "manager approve" button. Access to personal data needs **purpose, scope, duration, and authority**.

| Request field | Why needed? |
|---|---|
| `requester` | Identifies requesting person/account. |
| `business_task` | Actual task and business value. |
| `role_and_permissions` | Specific role/actions, avoiding "admin access". |
| `resource_scope` | Tenant, program, record/data group. |
| `data_categories` | Identifiability/sensitivity level and risk. |
| `purpose_or_case_ref` | Links to verified purpose/ticket/incident. |
| `duration_and_expiry` | How long access is needed, revocation triggers. |
| `approver_and_data_owner` | Who has authority to review need and conditions. |
| `privacy_security_review` | Whether additional review is needed for new purpose/recipient. |
| `audit_and_recertification` | How post-grant monitoring and review occur. |

**Access approval does not replace processing-basis assessment.** If data is not permitted for that purpose, a manager's signature and role assignment cannot "cure" it.

## 18. Just-in-time (JIT): permissions exist only when needed

**Just-in-time access** grants sensitive permissions only for the duration of a task, rather than keeping standing access. In a support case or incident, need can be evidenced by a ticket/incident and valid approval.

### Illustrative JIT flow

1. Actor authenticates and states task, resource, and reason.
2. Authoritative source verifies the person is assigned to the task and the purpose meets conditions.
3. Data Owner/Security or an authorized workflow assesses risk, limits scope, and checks conflicts.
4. System grants a **temporary role/action** bound to tenant, ticket, expiry, and other conditions.
5. Actor operates in a controlled environment; sensitive operations are logged appropriately.
6. Upon expiration, ticket closure, or task completion, access is revoked and post-reviewed.
7. Check sessions/tokens/caches so stale permissions cannot be used out of bounds.

### Example

A support engineer troubleshooting a course bug needs to view **error codes and one course's status for one learner for 20 minutes**, not read all records for a day. JIT can scope by resource and terminate early once resolved.

**20 minutes is purely illustrative**, not a universal requirement. Decisions must weigh availability and real need while checking enforcement paths outside IAM (e.g., BI, support tools).

## 19. Break-glass: bounded emergency access

**Break-glass** is an elevated access flow prepared for emergencies when normal controls would impede protecting systems or people. It is not a permanently enabled `SUPER_ADMIN` role for every employee.

| Measure | Control example |
|---|---|
| Activation condition | Defined incident only, with incident reference. |
| Subject | Trusted identity, appropriate authentication, limited eligible personnel. |
| Granted permissions | System/records needed for remediation, avoiding out-of-scope profile reads. |
| Duration | TTL/termination condition on permissions; never permanent. |
| Logging | Record actor, reason, action, object, outcome without duplicating private payloads. |
| Notification | Alert Security/Owner contacts and perform post-review per procedure. |
| Fallback procedure | Process for when IAM itself is down, still preserving evidence. |
| Post-incident | Review legitimacy of use, revoke, and handle temporary exports. |

**Emergencies do not automatically permit using data for unrelated purposes.** If remediation conflicts with mandatory legal conditions, escalate to authorized contacts and consider less intrusive options.

## 20. Service accounts, API keys, and workload identities

RBAC applies beyond employees. Jobs, API services, notebooks, or integrations can each have distinct **principals**, roles, and permissions.

### Common anti-patterns

- All microservices share one `db_admin` service account.
- Analytics job has permission to read account profiles, tickets, tokens, and exam scores to compute a single aggregate KPI.
- Export worker uses a non-expiring token with cross-tenant permissions.
- A vendor API key is shared between staging and production.
- A service token holds broad permissions without an owner or review when teams change.

### Governance direction

1. Assign **separate identities per workload and environment**, avoiding shared credentials.
2. Design **permissions by action and dataset** needed for the job.
3. Use short-lived/securely managed credentials where appropriate; rotate and revoke.
4. Separate **service-to-service authorization** from user permissions; when acting on a user's behalf, preserve/check authorized scope.
5. Prevent **confused deputy** behavior: a privileged service must not execute out-of-scope requests merely because a client supplies an ID.
6. Track **owner, purpose, accessed data, expiry, and consumers** in an inventory.
7. Test permissions when services change environments, add events, or integrate vendors.
8. Never write tokens/secrets to request logs or shared documentation.

**A validly signed service token does not prove a request on behalf of a user is valid**; verify the actor/represented person, tenant, and resource rights in context.

## 21. API authorization: RBAC must reach every request

Hiding an "Export" button in the UI when a user lacks a role improves UX, yet **does not protect the API from direct requests**.

A backend decision should rely on:
- Trusted identity and role source.
- Specific action.
- Actual requested resource, not merely resource type.
- Actor's tenant/program/ownership/task relationship.
- Field/response limits, data categories, and purpose.
- Expiry, policy version, grant status, and resource state.
- Cases requiring extra review/restrictions.

### BOLA/IDOR flaw

A learner sends:

~~~text
GET /api/learners/1001/progress
~~~

and changes `1001` to `1002`. If the API only checks role `LEARNER` without verifying **the learner owns the record**, data can leak. This is an object-level authorization flaw, commonly described as **Broken Object Level Authorization (BOLA)** or a form of **Insecure Direct Object Reference (IDOR)**.

### Function-level flaw

A B2B admin with `report.read` calls:

~~~text
POST /api/reports/export-all
~~~

If the system checks only `role=B2B_ADMIN` without distinguishing **read vs export**, it may generate an organization-wide data dump. Both function-level and object-level permissions must be designed and tested.

### Property-level flaw

An endpoint returns the right record yet includes `support_message` and `identity_document` even though the admin needs only `completion_state`. Apply **field-level filtering**, use-case-specific schemas, and response tests—not just row-level authorization.

## 22. A safe and explainable check order

An API flow might follow these steps:

~~~mermaid
flowchart TD
    REQ["HTTP/API request"] --> AUTHN{"Valid Session/Token?"}
    AUTHN -->|"No"| DENY["Safe deny"]
    AUTHN -->|"Yes"| ACL["Fetch actor, roles, grants from trusted source"]
    ACL --> ACTION{"Permission for action?"}
    ACTION -->|"No"| DENY
    ACTION -->|"Yes"| SCOPE{"Valid tenant, program, subject, relationship?"}
    SCOPE -->|"No"| DENY
    SCOPE -->|"Yes"| PURPOSE{"Purpose, processing conditions, and expiry valid?"}
    PURPOSE -->|"No/unclear"| REVIEW["Halt unapproved activity / route to review"]
    PURPOSE -->|"Yes"| DATA["Query with narrow scope"]
    DATA --> FIELDS["Apply field allowlist and obligations"]
    FIELDS --> AUDIT["Minimal audit, return safe result"]
~~~

**The order in the diagram is a mental model**, not a mandate that every system call identical services in this exact sequence. For instance, permissions might be evaluated in the query layer or use policy caches, provided it creates no "wrongful access window" and remains verifiable. Never trust unverified client-declared `purpose`, `tenant`, or `role`.

### Fail closed and availability

If the policy service fails, sensitive data should not automatically open up "to keep the system running". Designs need **safe denials, monitoring, clear explanations, and controlled recovery/emergency paths**, especially for essential functions.

## 23. YAML policy sample: RBAC combined with scope

The sample below is an **illustrative data contract/policy**, not an approved configuration. Unconfirmed fields must remain in review status.

~~~yaml
policy_id: LEARNHUB_B2B_REPORT_ACCESS_V1
service_name: SECURITY_DATA_PROTECTION_PRIVACY
governance_status: DRAFT_REQUIRES_REVIEW
policy_owner: learning_data_owner
privacy_legal_review: PENDING_CONTEXTUAL_REVIEW
processing_purpose:
  id: ASSIGNED_PROGRAM_REPORTING
  description: report_progress_for_authorized_training_program
subjects:
  - role: B2B_PROGRAM_ADMIN
    issuer: trusted_identity_provider
    membership_source: approved_enterprise_admin_directory
permissions:
  - action: report.read_completion
    resource: assigned_training_program
  - action: report.export_completion
    resource: assigned_training_program
    extra_review: REQUIRED_BY_EXPORT_POLICY
scope:
  tenant_from: server_verified_membership
  programs_from: server_verified_delegation
  learners_from: verified_program_assignments
  never_trust_client_scope_alone: true
allowed_fields:
  - program_learner_reference
  - assigned_course_reference
  - completion_state
excluded_fields:
  - personal_b2c_purchase_history
  - support_ticket_content
  - raw_login_events
  - exam_answers
  - dropout_risk_score
access_obligations:
  - restrict_row_level_to_authorized_program
  - apply_field_allowlist_before_response
  - audit_decision_without_raw_personal_payload
  - respect_access_expiry_and_revocation
export_policy:
  approved_channel: REVIEW_REQUIRED
  file_retention_ref: TO_BE_APPROVED
data_retention_policy_ref: TO_BE_APPROVED
rights_workflow_ref: PRIVACY_REQUESTS
change_triggers:
  - new_data_field
  - new_recipient
  - new_role
  - tenant_scope_change
  - purpose_change
  - ai_output_added
  - retention_change
~~~

### Key points when reading the YAML

- `B2B_PROGRAM_ADMIN` is a role **permitting policy-governed actions**, not granting access to entire learner accounts.
- `server_verified_membership`/`server_verified_delegation` requires an authoritative source for tenant/program.
- `allowed_fields` governs APIs/CSVs as well, not just visible UI columns.
- `REVIEW_REQUIRED`, `PENDING_CONTEXTUAL_REVIEW`, and `TO_BE_APPROVED` are **incomplete states**; never mark approved just because the YAML parsed cleanly.
- `processing_purpose` supports business scope checks but **does not create a statutory lawful basis**.
- Policies must be enforced at real call sites and **re-evaluated** when purpose, recipients, or schemas change.

## 24. JSON sample of a subject's grant

A runtime grant can bind a role to a tenant, program, and expiration. Below is a hypothetical payload:

~~~json
{
  "principal_ref": "ACTOR-ADMIN-204",
  "grant_version": 17,
  "role": "B2B_PROGRAM_ADMIN",
  "allowed_actions": [
    "report.read_completion"
  ],
  "tenant_scope": "TENANT-A",
  "program_scopes": [
    "PROGRAM-PRIVACY-01"
  ],
  "expires_at": "2026-12-01T06:00:00Z",
  "issuer": "trusted_policy_service",
  "status": "ACTIVE"
}
~~~

**Never rely on the mere presence of `issuer` in client-sent JSON.** Grants must be issued/read from trusted sources, verifying signatures, timestamps, audience, and revocation status per architecture. Putting every permission field inside a JWT may be unnecessary; many systems look up policies from the backend to avoid stale tokens.

### When permissions change

If an admin is removed from a program, the system must handle **sessions/tokens/caches and permission queries** per policy so legacy access does not persist. A future `expires_at` timestamp does not keep revoked access valid.

## 25. API authorization and field filtering pseudocode

~~~text
function getProgramCompletion(actorContext, requestedProgramRef):
    actor = verifyTrustedIdentity(actorContext)
    if actor is null:
        return safeDeny("UNAUTHENTICATED")

    grant = activeGrantFromAuthority(actor.id)
    if grant is null or grant.isRevoked or grant.isExpired:
        return safeDeny("NO_ACTIVE_GRANT")

    if not grant.hasRole("B2B_PROGRAM_ADMIN"):
        return safeDeny("ROLE_NOT_ALLOWED")

    if not grant.allowsAction("report.read_completion"):
        return safeDeny("ACTION_NOT_ALLOWED")

    if not approvedProcessingPurpose("ASSIGNED_PROGRAM_REPORTING"):
        return safeReview("PROCESSING_NOT_APPROVED")

    program = trustedProgramService.get(requestedProgramRef)
    if program is null:
        return safeDeny("RESOURCE_UNAVAILABLE")

    if not serverVerifiedMembership(actor, program.tenantRef):
        return safeDeny("RESOURCE_UNAVAILABLE")

    if not serverVerifiedProgramDelegation(actor, program.ref):
        return safeDeny("RESOURCE_UNAVAILABLE")

    records = progressRepository.query(
        tenantRef=program.tenantRef,
        programRef=program.ref,
        onlyAssignedLearners=true
    )

    rows = records.map(
        fieldAllowlist=[
            "program_learner_reference",
            "assigned_course_reference",
            "completion_state"
        ]
    )

    minimizedAudit(
        actorRef=actor.auditRef,
        action="report.read_completion",
        resourceScope=program.ref,
        policyVersion=grant.version,
        outcome="ALLOW"
    )

    return safeResponse(rows)
~~~

**Pseudocode is not production code.** Real systems must also manage access decision caching, transactions, cross-source errors, pagination, batch authorization, responses hiding existence of others' records, query injection, export controls, and log protection. What must hold is **deny by default, scope verification, field minimization, and trusted permission sources**.

### Not every query needs to load the full object

For sensitive info, push **scope into the query** and select only allowed columns rather than fetching everything and filtering client-side. With batching/caching, ensure every returned record satisfies scope; do not check only the first item.

## 26. Authorization in data warehouses, BI, and notebooks

Application RBAC does not automatically protect data copied to a warehouse. An analyst with BI access might query raw tables, join with payment data, or export identifying files.

### Layers to examine

| Layer | Access decision | Privacy question |
|---|---|---|
| Approved datasets | Which datasets can the analyst use? | Is there a defined analytical purpose and necessary data level? |
| Row/tenant scope | Only permitted programs or tenants? | Could B2B/B2C data be improperly mixed? |
| Column masking | Which columns need/don't need display? | Are emails, IPs, or detailed scores needed? |
| Identity mapping | Who can join pseudonyms back to identity? | Could users be re-identified out of purpose? |
| Export/notebooks | Where can data be downloaded/copied? | Does this create new copies/vendors and differing retention? |
| Query history | Do audits log raw SQL containing PII or results? | Do query logs become a new private info store? |

**Masking and tokenization do not automatically render data anonymous.** Assess linkability, small groups, and external sources; prefer aggregated data when sufficient for the purpose.

### Example

To measure program completion rates, an analyst can use `program_ref`, assigned learner count, and completion count. Permission to read full `support_message` or `identity_document` **does not stem from computing this KPI**.

## 27. Exports, sharing, and access to derived data

A role may need to **view** a report without **taking data out of the system**. Exporting, printing, copying, link sharing, and transmitting data to vendors create new processing paths.

### Separating read from export

- `report.read_completion`: view report with record/field authorization.
- `report.export_completion`: download file, with separate purpose and recipient evaluation.
- `report.share_external`: adds recipients; may require extra contracts/bases/conditions.
- `report.admin_manage_shares`: manages sharing permissions without automatically reading all underlying data.

### Checklist at export time

1. Is the actor's permission **for the export action** still valid?
2. Are tenant/program/records and **approved fields** exact?
3. Can **aggregated data or fewer columns** be exported instead?
4. Are transfer channels and destinations governed?
5. Is there personal data in **filenames, headers, comments, or metadata**?
6. Could the file be opened in spreadsheet software and evaluate strings as formulas?
7. Are **retention rules, owners, copies, and revocation/deletion paths** defined?
8. How do individual rights or data corrections affect already-issued files?

**A downloaded file does not vanish when a role is revoked.** Design export permissions and copy lifecycles upfront, not merely dashboard access controls.

## 28. Data governance in Support and ticket-scoped access

Support systems are often where **data leaks via free-form text**. The `SUPPORT_AGENT` role should be only part of the condition.

### Ticket-scoped access model

| Step | Question |
|---|---|
| What does the user need help with? | Account, billing, progress, or privacy rights? |
| Which agent is assigned? | Is the ticket assignment still active? |
| Which data is needed? | Account status, error code, progress event, or transaction? |
| Are sensitive fields needed? | If so, can it escalate to a specialized team/JIT? |
| What can the agent do? | Read summary, request source correction, or edit directly? |
| When the ticket closes? | Do access/URLs/tokens and temporary exports expire? |

### Progressive disclosure

The UI can display `course_ref` and `enrollment_status` by default, while extra data requires a **verifiable reason/task**, not merely a "Show all" button. Specialized fields may require dedicated contacts; avoid granting every agent all-record access "because rare cases happen".

**Do not force users to upload government IDs for routine questions** just to give a ticket enough "assurance". Verification strength must match the action and risk.

## 29. AI data: roles reading outputs differ from training roles

On a learning platform, Data/AI teams may use progress data to build course recommendations, yet **inferred outputs** themselves can be personal data when linked to learners.

### Separating permissions

- `ai_dataset.read_approved_features` — access feature sets for an approved purpose.
- `ai_model.train_approved` — train within controlled bounds.
- `ai_model.read_evaluation_metrics` — view quality metrics, potentially aggregated.
- `ai_result.read_for_support` — read learner-related outputs when a task requires.
- `ai_result.export_individual` — high-impact permission, closed by default.
- `ai_model.manage_versions` — manage models/versions without necessarily reading individual learner identities.

### Risks to evaluate

| Use | Potential harm | Review conditions |
|---|---|---|
| Support at-risk learners. | Wrong recommendations, lack of transparency, or distress. | Purpose, needed data, contestability. |
| AI scores exported to HR. | Mislabeling, lost opportunities, power imbalance. | New purpose/recipient, basis, harm, and PIA/DPIA where needed. |
| Notebooks can join embeddings with identity. | Behavioral profiling and re-identification. | Separate identity mapping rights, purpose-scoped access. |
| Training dataset uses support tickets. | Unexpected disclosure beyond original purpose. | Separate data-source and training-purpose evaluation. |
| Stale outputs remain in BI. | Decisions based on inaccurate data. | Retention, correction, lineage, recipient limits. |

**An `ML_ENGINEER` role does not grant legal authority to use all data for AI.** RBAC must tie into data governance, impact assessment, individual rights, and output design.

## 30. Data subject rights and RBAC

Data subjects may exercise rights of information, access, rectification, erasure, restriction, objection, withdrawal of consent, or other rights **depending on applicable law**. Teams fulfilling rights may need cross-system access, yet must not receive a permanent `READ_ALL_DATA` role for that reason.

### Permissioned fulfillment process

1. **Intake and proportionate verification:** does the requester have authority over the relevant data? Avoid requiring sensitive IDs for every general inquiry.
2. **Define case and scope:** accounts/activities/data groups, which right is handled, statutory deadlines.
3. **Assign role and task access:** operators view appropriate data subsets; special data follows escalation paths.
4. **Controlled collection/reconciliation:** trace DB, BI, caches, exports, model outputs, and vendors within scope.
5. **Exception decisions:** Privacy/Legal assess parts requiring retention and appropriate conditions; operators do not decide every exception alone.
6. **Execution:** issue scoped edit/delete/restriction commands or generate protected copies per authorization.
7. **Truthful response:** explain processed parts, pending parts, or lawful retentions; never declare complete solely because one job succeeded.
8. **Revoke temporary access:** close case, manage exports and evidence on schedule.

### Balancing point

RBAC should not **obstruct valid individual rights** because "nobody has a role to view RESTRICTED data". Instead, establish **escalation/specialized paths and narrow controls** for genuine tasks. Conversely, rights operators must never browse others' data out of case scope.

## 31. Privacy harm: what harms does RBAC prevent?

RBAC is often presented as stopping unauthorized outsiders. In privacy, evaluate **consequences to people**, including when an actor holds technical permission yet acts outside their task.

| Scenario | Potential harm | Access design to check |
|---|---|---|
| Support reads unrelated private tickets. | Private life exposure, embarrassment, anxiety, lost trust. | Ticket assignment, field-level, access reviews. |
| B2B admin views B2C personal courses. | Exposes personal interests, sensitive topics, out-of-context judgment. | Tenant/program/record separation. |
| HR receives AI dropout risk scores. | Mislabeling, lost training opportunities, adverse evaluation. | New purpose, recipient/export limits, impact review. |
| Analyst joins multiple tables to re-identify. | Unexpected behavioral profiling, loss of autonomy. | Separate identity mapping, dataset/purpose scope. |
| Engineer holds standing production access. | Increases exposure surface and out-of-task use. | JIT, least privilege, reviews, audits. |
| Compromised account holds many roles. | Attacker reaches wide scope, severe impact. | Limit concurrent roles, auth, revocation, SoD. |
| Flawed delete permission wipes others' data. | Lost certificates/records, hard to recover and fulfill rights. | Action-level, record-level, approval, and testing. |

**Harm is not proportional to record count.** A single highly sensitive ticket read by the wrong person can be severe, even if just one record. An aggregate report may need re-identification checks when groups are very small.

### PIA/DPIA

When opening read access or using data for new purposes—especially involving legally sensitive data, AI profiling, large-scale monitoring, or employment relationships—evaluate **privacy risk assessments and PIA/DPIA under genuinely applicable conditions**. RBAC is **a risk-mitigation measure**, not a substitute for establishing necessity, basis, harms, and rights.

## 32. Auditing and access review: verifying without excessive surveillance

Access decisions require evidence to investigate, review, and demonstrate in-scope operations. However, **audit logs can themselves be personal data of employees and learners**.

### Reference audit content

| Field | Goal | Data minimization approach |
|---|---|---|
| Actor reference, principal type. | Controlled accountability. | Use appropriate references; restrict mapping tables. |
| Role/grant/policy version. | Know which rules were active. | Never store credentials/tokens. |
| Action and allow/deny/review result. | Verify decision. | Never log full read payloads. |
| Resource type and scope. | Investigate cross-tenant or wrong-resource access. | Avoid detailed names/profiles when unneeded. |
| Purpose/ticket/incident reference. | Reconcile task and permission. | Never embed sensitive ticket content. |
| Timestamp, permission expiry. | Check JIT, revocation, and anomalies. | Grounded retention, narrow log read rights. |
| Export event. | Detect copies and sharing scope. | Never log the file itself. |

### Access recertification

On schedule and upon task changes, Data Owners/authorized teams should verify:
- Who still holds a role **without a corresponding task**?
- Do permissions exceed needed **tenants, programs, or data categories**?
- Does role hierarchy grant unintended privileges?
- Are export, grade update, deletion, and role management permissions separately monitored?
- Do service accounts/credentials and vendor access still have owners and purposes?
- Have permissions been revoked across **BI, caches, tokens, and nested groups**?
- Which exceptions/JIT grants are overdue or lack post-review?

**Do not conclude an employee committed misconduct solely from off-hours access**; shifts, cross-timezone travel, or assigned tasks may explain it. Investigations require grounds, procedures, recipient limits, and respect for employee privacy.

## 33. RACI: responsibilities for designing and operating RBAC

**RACI** is an internal responsibility matrix: R = Responsible (does the work), A = Accountable (owns outcome/approval per assignment), C = Consulted, I = Informed. The example below **does not establish controller/processor or DPO legal roles**.

| Activity | Product/Business | Data Owner | Privacy/Legal | Engineering/IAM | Security/Ops |
|---|---|---|---|---|---|
| Define use cases and processing purposes. | **A/R** | C | C | C | I |
| Classify data, recipients, and need-to-know scope. | R | **A/R** | C | C | C |
| Review statutory basis, notice, rights, and conditions. | C | C | **A/R** within expertise | C | C |
| Define role/permission catalog, SoD, and scope. | C | **A** on data need | C | **R** technical | R/C |
| Implement API authorization, field filtering. | C | C | C | **A/R** | C |
| Implement IAM/JML/JIT and session revocation. | I | C | C | **R** | **A/R** per ops |
| Grant access to a specific actor. | C | **A** per data scope | C if sensitive/review needed | R execution | R control |
| Test cross-tenant/IDOR/field/export. | **A** product readiness | C | C | **R** | R/C |
| Handle access incidents and investigations. | C | C | C on obligations | R remediation | **A/R** coordination |
| Review stale access and exceptions. | C | **A/R** need | C | R technical | R oversight |
| Handle privacy requests. | C | C | C/A per workflow | R in systems | R coordination |

For large initiatives with multiple teams, break into sub-decisions so **each has one clear A**. RACI does not allow someone to self-approve unlawful processing and does not replace SoD.

## 34. Case study: redesigning RBAC for LearnHub B2B/B2C

**Hypothetical context:** LearnHub lets learners enroll in personal courses and take enterprise-assigned programs. Enterprise A wants progress reports; Support handles enrollment errors; Data measures completion rates. Initially, `B2B_ADMIN` had `learner.read_all` and `report.export_all`; `SUPPORT` had `learner.update_all`.

### 34.1. Identifying risks in the initial design

- Admin A can read self-purchased B2C courses and other enterprises' courses when querying by email.
- Support can alter exam scores or learner statuses outside tickets.
- Exports create copies that may be shared without control.
- Analysts can join identities with logs and AI scores outside KPI calculation purposes.
- The system lacks clear role owners, making revocation difficult when staff change roles.

### 34.2. Splitting use cases

| Use case | Minimum role | Permission | Mandatory scope |
|---|---|---|---|
| Learner views own progress. | `LEARNER` | `progress.read_self` | Authenticated subject and entitled courses. |
| Enterprise admin views completion. | `B2B_PROGRAM_ADMIN` | `report.read_completion` | Authorized tenant/program, approved columns. |
| Admin downloads report. | `B2B_PROGRAM_ADMIN` + separate export right. | `report.export_completion` | Same scope plus export/copy conditions. |
| Support resolves course access error. | `SUPPORT_AGENT` | `ticket.read_assigned_summary`, `enrollment.read_assigned_status` | Open ticket, assigned agent, relevant course. |
| Billing handles refunds. | `BILLING_SPECIALIST` | `payment.read_assigned_transaction` | Related transaction/case, no learning data. |
| Analyst computes completion rate. | `DATA_ANALYST` | `analytics.read_approved_aggregate` | Approved dataset/purpose and aggregation level. |
| Security investigates incident. | `SECURITY_RESPONDER` | Incident-scoped log rights. | Incident/JIT and post-review. |

### 34.3. Defining a dedicated data gate for B2B reporting

Before returning a report, the backend must verify:
1. Actor is an authenticated admin.
2. Actor holds active `report.read_completion` permission.
3. Actor is authorized for **tenant and program** from a trusted source.
4. Learners and courses in results truly belong to the assigned program.
5. Return only **fields needed for the evaluated purpose**.
6. Exclude B2C purchase history, tickets, logs, and AI scores from the report.
7. If downloading CSV, run **separate export checks and copy lifecycle controls**.
8. Audit decisions without duplicating raw personal data.

### 34.4. Ticket-scoped Support design

Support can open only the enrollment status of the course matching the ticket. When progress needs correction, agents cannot alter scores beyond their authority; they escalate to contacts tasked with verifying data, correcting the source, and reconciling reports.

**Important caveat:** the design must prevent Support staff from **creating fake tickets and self-assigning them** to browse arbitrary profiles. Ticket sources/assignment relationships and create/assign rights must carry anti-abuse controls.

### 34.5. Sample test cases

| Code | Action | Expected result |
|---|---|---|
| LH-RBAC-01 | Admin A sends `tenant=B` in request. | Backend denies/returns no B data. |
| LH-RBAC-02 | Learner has one personal course and one assigned by A. | Report A contains only permitted program data. |
| LH-RBAC-03 | Report API returns `support_message` outside UI. | Contract test detects and blocks excess field. |
| LH-RBAC-04 | Admin has read yet calls export. | Export denied without separate permission/conditions. |
| LH-RBAC-05 | Support opens unassigned ticket. | Access denied. |
| LH-RBAC-06 | Support sends `update_grade=true`. | Backend rejects out-of-scope action. |
| LH-RBAC-07 | Ticket closes, agent reopens old URL. | Ticket-scoped permission expired. |
| LH-RBAC-08 | Analyst tries joining email table with behavior data. | Dataset/mapping and purpose controls block/govern. |
| LH-RBAC-09 | Admin A's delegation is revoked. | Sessions/tokens/caches stop out-of-scope reads. |
| LH-RBAC-10 | New role can export AI scores. | Triggers purpose, data, and risk review before grant. |

### 34.6. Release decision

The **minimal completion reporting** feature can launch after processing conditions, scope, and tests pass. Do not open `report.export_all` or `ai_result.read_individual` merely because a customer asks to "have as much data as possible". Features needing broader data require **separate designs, conditions, owners, and impact assessments**.

## 35. RBAC test matrix for CI and reviews

The test suite below is a **reference sample**. Every test needs synthetic data, valid synthetic actors, scope, and clear expected outcomes.

| Test ID | Scenario | Result |
|---|---|---|
| **RBAC-01** | Anonymous caller hits learner API. | Safe denial. |
| **RBAC-02** | Authenticated learner reads another's profile. | Denied at backend. |
| **RBAC-03** | Role lacks permission yet UI shows button. | API still denies. |
| **RBAC-04** | Role has read permission yet calls update. | Different action denied. |
| **RBAC-05** | Read role calls export. | Export not auto-granted. |
| **RBAC-06** | B2B admin tampers with tenant/program in URL. | Returns no unauthorized data. |
| **RBAC-07** | Same email has B2C and B2B data. | Records do not cross-bleed. |
| **RBAC-08** | User guesses another record ID. | Blocked against IDOR/BOLA. |
| **RBAC-09** | Endpoint returns right row with extra sensitive column. | Field allowlist blocks it. |
| **RBAC-10** | Elevate role by forging untrusted client-side token. | Signature/source verified, forged claim denied. |
| **RBAC-11** | Role changes after token issuance. | Revocation takes effect within designed bounds. |
| **RBAC-12** | Admin removed from program while session active. | Cannot continue reading program data. |
| **RBAC-13** | Agent self-creates/assigns ticket to spy on stranger. | Assignment/SoD prevents abuse. |
| **RBAC-14** | Support ticket closes. | Ticket access revoked/inaccessible. |
| **RBAC-15** | Employee changes teams, old role lingers. | Access review detects/revokes. |
| **RBAC-16** | Ownerless service account queries sensitive dataset. | Do not retain unclear access; route to review. |
| **RBAC-17** | Activate JIT without an active task. | Access not granted. |
| **RBAC-18** | JIT permission expires. | Blocks new access, including secondary APIs. |
| **RBAC-19** | Break-glass activated. | Auth/limits/audit/post-review per procedure. |
| **RBAC-20** | Role inherits unintended permissions. | Role hierarchy test catches conflict. |
| **RBAC-21** | Same person requests and self-approves sensitive access. | SoD blocks where separation required. |
| **RBAC-22** | Analyst queries identity mapping table when needing only aggregates. | Denied or reviewed for distinct purpose. |
| **RBAC-23** | AI job uses dataset out of purpose. | Training access not granted by default. |
| **RBAC-24** | File export via UI-less API path. | Checks action, scope, fields, retention. |
| **RBAC-25** | Role revoked while BI/cache still permits. | Reconcile all secondary access paths. |
| **RBAC-26** | Privacy request operator accesses out-of-case profile. | Case/system authorization blocks. |
| **RBAC-27** | Permission exception outlasts expiry. | Revoked or routed to justified review. |
| **RBAC-28** | Policy service errors; system tries opening everything. | Fail-safe by risk, never auto-grant broad access. |
| **RBAC-29** | Audit log contains raw sensitive request body. | Test catches log data violation. |
| **RBAC-30** | New feature adds AI score field to shared response. | Regression test blocks field leakage, triggers review. |

### Priority test groups

- **Negative tests:** lacking role, wrong tenant, wrong record, wrong action, wrong field.
- **Boundary tests:** token expiry, role change, newly closed ticket, record transferred across tenants.
- **Workflow tests:** JIT grant/revocation, SoD approvals, exports/copies.
- **Privacy regressions:** added fields, inferred data, vendors/SDKs, subject rights.
- **Observability:** audit captures sufficient evidence without leaking sensitive data.

**Never put real personal profiles into tests when synthetic data suffices.** Passing a test on the main endpoint does not prove secondary APIs, BI, caches, batch jobs, and exports enforce the same policy.

## 36. Metrics for RBAC effectiveness

Access control quality metrics should focus on **excess privilege, scope errors, and remediation capability**, not just counts of roles created.

| Metric | Question | Limitation |
|---|---|---|
| Roles lacking owners or task documentation. | Who is accountable for granting/removing access? | Well-named roles alone do not prove minimal access. |
| Direct permissions outside role catalog. | Are grant paths bypassing governance? | Exceptions can be valid; check context. |
| Long-unused granted permissions. | Is privilege creep occurring? | Do not automatically assume employee wrongdoing. |
| Stale permissions remaining after team transfer. | Is JML working properly? | Must inspect tokens, nested groups, BI, and service accounts. |
| Failed BOLA/cross-tenant tests. | Are records leaking out of scope? | One critical flaw outweighs many minor bugs. |
| % of APIs with tested field allowlists. | Is data minimization enforced on the backend? | Allowlists do not replace purpose assessment. |
| Exports lacking owner, recipient, retention. | Are copies uncontrolled? | Not all exports must be banned; conditions are needed. |
| Unreviewed JIT/break-glass uses. | Is temporary privilege turning permanent? | Low volume does not prove safety if scope is huge. |
| Service account permissions lacking purpose. | Is there workload "shadow access"? | Check secret rotation and downstream pipelines too. |
| Divergence between policy and access logs. | Does enforcement match design? | Audits omitting full payloads are intentional for privacy, not a quality gap. |
| Complaints of mis-shared data. | Did permissions/scope cause harm? | Zero complaints does not mean zero flaws. |
| Difficulty for users exercising rights? | Does authorization obstruct DSARs or corrections? | Do not optimize deny rates at the expense of user support. |

**Auditing employee behavior is also personal data processing.** Never use RBAC metrics for unlimited workforce surveillance or unassessed HR purposes.

## 37. Common mistakes

1. **"RBAC is adding a role column to the users table."** Lacks permission catalogs, scopes, constraints, lifecycles, and tests.
2. **"Successful login means viewing data is allowed."** Authentication is not authorization.
3. **"ADMIN role can view everything."** System administration does not imply need to read all personal data.
4. **"Read-only poses no risk."** Broad queries and exports can cause severe data exposure.
5. **"Database access allows using data for any purpose."** Violates purpose limitation without assessment.
6. **"Only check roles on the frontend."** Direct APIs, batches, and jobs still run.
7. **"Matching email domain means all B2C/B2B courses belong to enterprise admin."** Mixes out-of-program data.
8. **"Global RBAC alone suffices for multi-tenant."** Lacks record/tenant/program authorization.
9. **"Filtering rows means no need to filter fields."** Sensitive fields within a row still leak.
10. **"Create a separate role for every ticket."** Causes role explosion; use relationships and scopes.
11. **"Higher roles inherit all lower permissions."** Can open out-of-task privileges.
12. **"One person can self-approve their own permissions."** Creates conflicts where workflows require SoD.
13. **"Unexpired token means role is still valid."** Permissions may have been revoked.
14. **"Service accounts are machines so they need no governance."** Workloads still process personal data.
15. **"JIT means any purpose is valid."** JIT only limits permissions by time.
16. **"Break-glass is permanent unaudited access."** Must be a conditional emergency mechanism.
17. **"Export is the same as read."** Export creates copies and new recipients/lifecycles.
18. **"Hiding the CSV download button is safe."** Export APIs still need separate enforcement.
19. **"De-identified datasets are strictly anonymous."** Re-linkage risk may persist.
20. **"ML engineers can view any data to boost accuracy."** Training purposes and risks require separate review.
21. **"Support views all tickets in case help is needed."** Bind to tickets/tasks and progressive disclosure.
22. **"Privacy operators need permanent read-all access to all accounts."** Use case-scoped access.
23. **"Auditing eliminates the need to block access."** Audits detect post-facto.
24. **"Log full payloads to ease investigations."** Creates a new personal info repository.
25. **"Approved roles never need revisiting."** Tasks and relationships change.
26. **"DPIA/PIA exists so any role goes."** Documentation does not replace technical enforcement.
27. **"Data permissions belong solely to Security."** Product, Data, Privacy/Legal, and ops all share responsibility.
28. **"Zero complaints means authorization is right."** Users may be unaware of internal access.
29. **"Deny everything is safest."** Can block essential operations and valid subject rights.
30. **"Very specific permission names are enough."** Must prove actual record, field, and policy checks run.

## 38. Exercises with solutions

### Exercise 1 — Valid role, wrong person

**Scenario:** a learner holds role `LEARNER` and edits the URL ID to view someone else's grades.

**Hint:** Role only specifies operation type. Verify subject–record relationship on the backend; this is a BOLA/IDOR issue, unsolved by hiding URLs.

### Exercise 2 — B2B admin views personal courses

**Scenario:** enterprise A's admin receives all courses of learners having company-domain emails.

**Hint:** Restrict to authorized tenant and programs; separate B2C, specify recipients and purpose. Add negative tests with multi-context learners.

### Exercise 3 — Overbroad Support role

**Scenario:** to fix login errors, Support gets permission to view exam scores, payment history, and old tickets.

**Hint:** Split permissions and field allowlists, use ticket-scoped access. For special lookups, use escalation paths, JIT, and evidence instead of opening full profiles.

### Exercise 4 — Flawed hierarchy

**Scenario:** `TEAM_MANAGER` inherits `BILLING_SPECIALIST` and `SECURITY_RESPONDER` because managers "need to know everything".

**Hint:** Review permissions by task, not org hierarchy. Separate people management from transaction/log reads; test role hierarchy inheritance.

### Exercise 5 — Provisioning SoD

**Scenario:** an employee self-requests, self-approves, and self-grants `EXPORT_RESTRICTED_DATA`.

**Hint:** Separate request/approval/execution where risk warrants. Record owner, scope, expiry, review; exceptions require proper authority.

### Exercise 6 — Role explosion

**Scenario:** the system creates 500 roles for 10 tenants, 10 programs, and 5 staff groups.

**Hint:** Keep roles by task/action, using tenant/program attributes or relationships for scope. Govern attributes from trusted sources and test policies.

### Exercise 7 — Exporting with read-only access

**Scenario:** an admin can view a dashboard, yet can call an API to download a CSV of all learners.

**Hint:** Separate `read` and `export`, apply field/row scope on exports too; check destinations, copies, and retention.

### Exercise 8 — Stale token retains permissions

**Scenario:** an admin is removed from a program, yet their token lets them call the API until end of day.

**Hint:** Review token revocation, caches, policy queries, sessions, and lifetimes; choose risk-proportionate design rather than just UI role removal.

### Exercise 9 — AI data used out of purpose

**Scenario:** role `DATA_ANALYST` reads dropout risk scores; HR wants to use those scores to select employees.

**Hint:** This may be a distinct purpose/recipient; requires legal, harm, reliability, rights, and PIA/DPIA assessment where applicable. Never infer validity solely from existing role grants.

### Exercise 10 — Privacy request blocked by roles

**Scenario:** an operator cannot locate data in BI to fulfill a valid correction request.

**Hint:** Design case-scoped permissions and controlled escalation paths, providing enough data to fulfill rights without opening the whole warehouse permanently. Reconcile correction status downstream.

### Exercise 11 — Unbounded break-glass

**Scenario:** an emergency account holds permanent production rights with a shared password.

**Hint:** Require individual authentication, temporary/narrow access, auditing, justification, alerts, and post-review; shared accounts weaken accountability.

### Exercise 12 — Control logs repurposed as HR data

**Scenario:** HR uses agent profile-lookup counts from audit logs to rank productivity.

**Hint:** Processing logs for security does not authorize HR purposes. Assess new purpose, accuracy, harms, rights, and less intrusive measures.

## 39. Pre-release RBAC checklist

- [ ] **Actor, resource, action:** clearly documented subjects, operations, and resources involved?
- [ ] **Purpose and law:** roles not mistaken for lawful bases or data-reuse licenses?
- [ ] **Permission catalog:** clear action/object naming, not just `CAN_ACCESS_ALL`?
- [ ] **Least privilege:** no extra read/update/delete/export/manage-role permissions beyond tasks?
- [ ] **Need-to-know:** only fields and records genuinely needed for tasks are exposed?
- [ ] **Role Owner:** roles have owners, approvers, and review accountability?
- [ ] **Role hierarchy:** inherited rights checked, especially privileged and cross-purpose ones?
- [ ] **SoD:** conflicting actions identified and self-request/self-approval blocked where needed?
- [ ] **Multi-tenant:** permissions bound to tenant/program/subject/record on backend?
- [ ] **B2B/B2C:** enterprise reports and personal histories not mixed by email?
- [ ] **Field-level:** API uses allowlists instead of serializing full entities?
- [ ] **Action-level:** read, export, share, update, delete, approve, and manage roles separated?
- [ ] **Trusted inputs:** never trust client-declared role, tenant, purpose, or actor ID?
- [ ] **Token/session:** expiry, revocation, caches, and nested groups handled on permission changes?
- [ ] **JML:** onboarding grants, periodic reviews, transfers, and offboarding revocations defined?
- [ ] **JIT:** sensitive access carries scope, expiry, and appropriate approver?
- [ ] **Break-glass:** emergency rules enforce justification, limits, audits, and post-review?
- [ ] **Service principals:** workloads/API keys carry identity, owner, and minimal permissions?
- [ ] **Support:** ticket/relationship-scoped access, not all profiles?
- [ ] **Warehouse/BI:** governed by dataset, column, tenant, identity mapping, and export permissions?
- [ ] **AI:** training and output-reading roles separated; new purposes reviewed?
- [ ] **Vendor:** external recipients, roles, contracts, and sharing conditions evaluated?
- [ ] **Export:** scope, recipients, channels, copies, and retention governed by policy?
- [ ] **Data lifecycle:** copies in caches, BI, vendors, backups, and exports have owners/rules?
- [ ] **Rights:** operators have scoped paths to handle subject requests without reading excess profiles?
- [ ] **Audit:** logs minimal decisions/roles/scopes without raw PII/secrets?
- [ ] **Employee privacy:** access monitoring not automatically used for productivity scoring?
- [ ] **Risk/PIA/DPIA:** new risks assessed when expanding permission groups, exports, or AI?
- [ ] **Negative tests:** tested BOLA/IDOR, cross-tenant, field/action limits, and bypass paths?
- [ ] **Change review:** adding roles, fields, purposes, recipients, models, or vendors triggers re-review?
- [ ] **Release evidence:** test results and owners handling blockers exist, not just paper policies?

## 40. Takeaways and application

**Role-Based Access Control (RBAC)** governs **assigning permissions to roles and roles to subjects**, optionally adding sessions, role hierarchies, and constraints. It helps standardize access, support auditing, and reduce ad-hoc direct grants. However, RBAC **does not ensure privacy on its own** if a role still permits reading every record, every field, every tenant, and exporting everything.

Apply this decision chain:

**Evaluated processing purpose → task need-to-know → authenticated subject → valid role/permission → tenant/program/record relationship → field/action scope → expiry and protection obligations → minimal audit → revocation/review → testing secondary access paths.**

**Closing message:** RBAC success lies not in role count or neat permission tables, but in ensuring **the right person, right task, right data, right action, right scope, right time—with evidence the system truly enforces it**. Combined with Privacy by Design, data minimization, purpose limitation, transparency, and subject rights, RBAC becomes a practical control across the entire personal data lifecycle.
