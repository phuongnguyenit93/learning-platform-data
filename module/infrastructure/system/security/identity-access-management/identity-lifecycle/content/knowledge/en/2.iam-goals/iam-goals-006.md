# Principle of Least Privilege in IAM: Grant Only Necessary Access, Right Scope, and Right Duration

The **Principle of Least Privilege** (*PoLP*) requires that every identity—employee, partner, administrator account, application, or workload—hold only the permissions **genuinely needed to perform authorized duties**, on the necessary resources, for the necessary duration. When duties, relationships, or conditions change, the permission set must be re-evaluated and narrowed.

Within IAM's **Identity Lifecycle Management**, PoLP is not a one-time rule at account creation. It is a continuous objective across **Joiner – Mover – Leaver (JML)**: granting the right starting access, removing obsolete access upon role changes, and revoking remaining access paths upon departure. Systems such as HRIS, **IdP**, **SSO**, **SCIM**, **RBAC/ABAC**, PAM, applications, and auditing collaborate to achieve this goal.

For example, a customer support agent needs permission only to **read and update assigned tickets**. Granting broad rights to view all customer data, edit invoices, and administer accounts increases potential damage if the employee errs or the account is compromised. Least privilege shrinks the blast radius without hindering legitimate work.

## 1. Learning Objectives

After this lesson, learners should be able to:

1. Explain PoLP across **subject – action – resource – condition – duration**.
2. Distinguish least privilege from "no privilege", **need-to-know**, **default deny**, **separation of duties (SoD)**, and **Zero Trust**.
3. Organize a **role/entitlement catalog** with owners, task descriptions, scopes, and approval workflows.
4. Combine **RBAC, ABAC**, and relationship constraints to curb overly broad permissions.
5. Design Joiner grants, Mover transitions, and Leaver revocations to prevent **privilege creep**.
6. Apply **Just-in-Time (JIT)** and privileged access controls for sensitive tasks.
7. Govern least privilege for **service accounts, workload identities, API tokens, CI/CD**, and cloud systems.
8. Determine effective permissions including inherited rights, nested groups, and manual exceptions.
9. Test, measure, and audit to prove permissions are bounded and revoked on target systems.

## 2. What Does Least Privilege Actually Mean?

PoLP asks: **"Which exact capabilities does this subject need to complete assigned duties?"** Answering requires checking all five dimensions:

| Dimension | Question | Scope Example |
| --- | --- | --- |
| **Subject** | Which human or workload is acting? | Employee `P-2031` or job `billing-exporter-prod`. |
| **Action** | Read, create, update, delete, approve, or administer? | Only `invoice:read`, not `invoice:delete`. |
| **Resource** | Which specific dataset or system? | Tenant A invoices and Project Alpha. |
| **Context / condition** | What conditions must hold at use time? | ACTIVE account, valid MFA, no self-approval. |
| **Duration (time)** | How long must access exist? | Duration of project assignment or 30-minute JIT. |

A practical definition:

> **Least privilege = the smallest set of permissions, scope, and duration that still enables approved duties under secure conditions.**

"Smallest" is relative to **specific business needs**. There is no universal permission set for everyone. If an accountant must read reports across two units for financial consolidation, granting only one unit is **under-privileging**; granting enterprise-wide access without justification is **over-privileging**.

### 2.1. A Contrasting Scenario

An order management application has these operations:

```text
order:read
order:create
order:update-draft
order:approve
order:refund
order:delete
user:manage
```

An order processor needs `order:read`, `order:create`, and `order:update-draft` for assigned orders. If developers assign `APP_ADMIN` "to avoid requesting permissions," they inadvertently grant `order:refund`, `order:delete`, and `user:manage`.

The fix is not forcing staff to seek approval before saving every draft, but creating **clear task-aligned roles** and job-scoped granting policies.

## 3. PoLP's Place Among IAM Goals

IAM goals work together:

| Goal | Control Question | Relationship to PoLP |
| --- | --- | --- |
| **Right person** | Which subject is accessing, and are they verified? | Permissions attach to an identity with an accountable owner. |
| **Right access** | Which operations may be performed? | Retain only necessary permissions. |
| **Right resource** | On which specific objects? | Grant only duty-relevant scope. |
| **Right time** | When does access take effect and expire? | Enforce expirations, JIT, and JML revocations. |
| **Right context** | Are session, resource, device, and risk conditions suitable? | Prevent strong permissions from operating under unapproved conditions. |

PoLP **cannot replace** identity proofing, authentication, resource checks, or token protection. It limits blast radius when one link fails. A compromised account limited to reading one project's data usually causes far less harm than one able to administer all projects.

### 3.1. Comparison with Related Principles

- **Default deny:** an action is disallowed unless a valid permission/policy permits it. This enforces and complements PoLP.
- **Need-to-know:** viewing sensitive information must rest on job need; often a concrete specialization of PoLP for read access.
- **Separation of duties (SoD):** separates conflicting duties—e.g., voucher creators cannot self-approve payouts. SoD restricts permission/action combinations; PoLP restricts permissions needed per task.
- **Just-in-Time (JIT):** activates special privileges only when needed and expires them automatically, reducing **standing privilege duration**.
- **Zero Trust:** bases access decisions on continuous verification and appropriate policy; PoLP is a foundational pillar.
- **Defense in depth:** restricts permissions across layers—cloud IAM, database, API, and resources—so a single flaw does not expose the entire system.

## 4. Assigned Permissions vs. Effective Permissions

A user may hold more access than a direct role-management screen displays. **Effective permissions** represent the final permission set after evaluating every grant path and target-system policy.

```mermaid
flowchart LR
    S[Subject] --> D[Direct permissions]
    S --> G[Groups]
    G --> R[Inherited roles / groups]
    S --> J[JIT grants or exceptions]
    D --> E[Compute effective permissions]
    R --> E
    J --> E
    E --> C[Scope + conditions + deny]
    C --> A[ALLOW / DENY on resource]
```

Permissions can originate from:

1. **Direct roles** in the IdP or application.
2. **Group memberships**, including nested groups where supported.
3. **Direct ACLs / shares** on files, projects, repositories, or resources.
4. **Inherited roles** cascading from organization to project or child resources.
5. **Local entitlements** managed manually inside SaaS apps or databases.
6. **Active temporary / JIT roles**.
7. **Stale tokens / credentials** or live sessions holding capabilities not updated after revocation.

Platforms differ in how they combine/subtract permissions, inherit grants, or prioritize explicit denies. Analyze **the target system's evaluation rules** before concluding what a user can truly do.

### 4.1. Two Forms of "Over-Privileging"

**Over-broad at initial grant:** a report reader receives database admin rights. Root causes are usually coarse role design, rushed grants, or missing approvals.

**Accumulated over time:** a user switches roles three times while keeping groups, ACLs, and tokens from prior duties. Root causes are typically Mover workflows that only **add** without **removing** and reconciling.

Both require fixing: sound initial access design and **continuous lifecycle governance**.

## 5. Designing Permissions by Action, Data, and Scope

Least privilege begins with a sufficiently clear permission model.

### 5.1. Separating Operations with Different Impact

An overly broad permission like `DOCUMENT_ALL` is hard to govern. Split it into:

| Permission | Meaning | Reference Sensitivity |
| --- | --- | --- |
| `document:read` | View permitted documents. | Depends on document classification. |
| `document:create` | Create documents in permitted projects. | Medium. |
| `document:update` | Edit documents within scope. | Medium/high. |
| `document:share` | Expand who can view a document. | High if documents are sensitive. |
| `document:export-bulk` | Download data in bulk. | High. |
| `document:delete` | Delete data. | High, depending on recoverability. |
| `document:manage-policy` | Alter others' permissions. | Very high. |

These tiers are illustrative. Organizations must assess risk by **data, business workflows, environment**, and real-world impact.

Finer granularity is not always better. Splitting into thousands of ownerless, cryptic permissions makes operations and reviews ineffective. Granularity should distinguish **responsibilities and significant risk boundaries**.

### 5.2. Attaching Resource Scope to Permissions

The `invoice:read` permission must bind to a scope:

```yaml
entitlement:
  subjectId: P-2031
  permission: invoice:read
  scope:
    tenantId: TENANT-A
    departmentId: FINANCE
    projectIds:
      - PROJECT-ALPHA
  validFrom: "2026-12-01T00:00:00Z"
  validUntil: "2027-01-31T00:00:00Z"
  approvedBy: DATA_OWNER_FINANCE
```

This sample illustrates **the scope of a grant**, not a SCIM format or vendor schema. Scope and expiration must be **enforced by the target application**, not merely recorded in the approval tool.

### 5.3. Narrowing Access to Sensitive Data

Beyond record filtering, apply as needed:

- **Row-level security:** restrict rows by tenant, project, owner.
- **Column/field-level control:** mask salary, national IDs, or unneeded personal data.
- **Read-only instead of write:** allow queries without edits or deletes.
- **Masking and aggregation:** deliver needed statistics without exposing raw records.
- **Restricting bulk exports:** separate viewing a single record from downloading entire datasets.

Permission to view a detail page does not imply permission to export millions of rows. **Search, export, download, reporting, and background jobs** must enforce identical data boundaries.

## 6. RBAC: Building Job-Aligned Roles

**Role-Based Access Control (RBAC)** bundles permissions that routinely accompany one responsibility, reducing per-person permission administration.

Finance system example:

| Role | Responsibility | Baseline Permissions |
| --- | --- | --- |
| `INVOICE_VIEWER` | Look up authorized invoices. | `invoice:read`. |
| `INVOICE_AUTHOR` | Create and update draft invoices. | `invoice:read`, `invoice:create`, `invoice:update-draft`. |
| `INVOICE_APPROVER` | View and approve invoices within limit. | `invoice:read`, `invoice:approve`, plus SoD check. |
| `FINANCE_AUDITOR` | Review audit trails. | `invoice:read`, `audit:read` within audit scope. |

Holding a role does not guarantee action across **every invoice**. Tenant scope, department, monetary limits, and business rules still apply.

### 6.1. Designing Maintainable Roles

1. **Start from job tasks:** document routine duties by function rather than blindly cloning a predecessor's roles.
2. **Define required baseline:** include necessary permissions; separate rare sensitive privileges.
3. **Assign an owner:** each role needs an accountable owner to approve changes and review members.
4. **Use meaningful names:** avoid vague names like `POWER_USER` unless strictly defined.
5. **Separate business roles from infrastructure roles:** reading reports does not require database admin rights.
6. **Review when duties evolve:** product, data-source, or workflow changes can render legacy roles overly broad.

**Role explosion** occurs when creating distinct roles for every combination of tenant, project, region, title, and condition. Mitigate by having roles represent **action capabilities** paired with **ABAC** policies for varying conditions.

### 6.2. Granting Roles via IdP Groups Does Not Guarantee Completion

An IdP can assign groups and sync them via SSO/SCIM to applications. Still, verify:

- Which exact application roles do IdP groups map to?
- Which local roles can be granted **out-of-band**?
- Does SCIM properly sync group memberships and account status?
- How much sync lag delays grants or removals?
- Do old sessions and tokens retain stale role claims?

A **provisioning success response** only proves one step executed; proving PoLP requires **reconciling effective permissions in target applications**.

## 7. ABAC and Resource Relationships Narrow Scope Further

**Attribute-Based Access Control (ABAC)** evaluates trusted attributes of subject, resource, action, and context. A reader role can be constrained by tenant, project, and classification.

Example:

```text
PERMIT document.read WHEN
    subject.status == ACTIVE
    AND subject.hasRole("DOC_READER")
    AND subject.tenantId == document.tenantId
    AND document.projectId IN subject.assignedProjects
    AND subject.clearanceLevel >= document.classificationLevel
    AND document.status == ACTIVE

OTHERWISE DENY
```

This is policy **pseudocode**. Classification comparisons require a defined ordering; attributes like `assignedProjects` must come from trusted sources, never request bodies.

Some resources also require **relationship** conditions:

```text
canUpdateTicket(subject, ticket) =
    subject.active
    AND subject.hasPermission("ticket:update")
    AND subject.tenantId == ticket.tenantId
    AND (
        ticket.assigneeId == subject.id
        OR subject.id IN ticket.authorizedTeam
    )
```

This illustrates *relationship-based access control* (**ReBAC**). Relationships come from trusted business databases and update as ticket ownership changes.

### 7.1. "Right Context" Does Not Replace Permissions

For example, even from a managed device, corporate IP, and strong MFA, an employee lacking `payroll:export` still **cannot export payroll**. Favorable context signals never fabricate missing permissions.

Conversely, holding `payroll:export` does not guarantee export in a session lacking required authentication assurance. PoLP holds via **combined conditions**, not a single signal.

## 8. PoLP in Joiner: Granting the Right Initial Baseline

During **Joiner**, newcomers need a standard permission set sufficient to start work. Ideal flow:

1. **Authoritative source** (HRIS, contractor management) confirms relationship, title, unit, start date, and manager.
2. IAM binds the record to the right stable IdP identity.
3. Job role maps to defined **baseline roles/entitlements**.
4. Sensitive or non-baseline access goes through **separate requests and approvals**.
5. Target systems receive accounts/groups via SCIM or provisioning APIs where supported.
6. Effective permissions are verified across tenant, scope, environment, and expiration.
7. Log approver, justification, per-app status, and exceptions.

**Scenario:** a new support agent needs only to manage their team's tickets. A baseline template might be:

```yaml
subjectCategory: EMPLOYEE
jobFunction: CUSTOMER_SUPPORT
baselineEntitlements:
  - permission: ticket:read
    scope: ASSIGNED_TEAM
  - permission: ticket:reply
    scope: ASSIGNED_TICKETS
privilegedEntitlements: []
```

This template describes design intent, not a specific IAM vendor schema. Business owners must review baselines whenever duties shift.

### 8.1. Avoid Copying All Permissions from a Former Employee

A common shortcut is "give the new hire the same access as the person previously in this seat." This clones **special privileges, overdue exceptions, legacy task roles**, and unnecessary direct grants.

If using a peer as reference, **reconcile against the role catalog and current job duties**, flagging out-of-baseline access for scoped approval rather than cloning blindly.

## 9. PoLP in Mover: Recomputing Permissions Instead of Only Adding

During **Mover**, users change roles, units, projects, or relationship types. The primary risk is **privilege creep**: old-duty permissions remain active while new ones are added.

A helpful approach compares:

```text
desiredPermissions = baseline(newRole)
                   + approvedActiveExceptions
                   + currentResourceRelationships

permissionsToRevoke = currentEffectivePermissions
                    - desiredPermissions

permissionsToGrant  = desiredPermissions
                    - currentEffectivePermissions
```

This is a conceptual formula. Set subtraction must distinguish **grant source and scope** while respecting platform inheritance rules. An effective permission cannot be considered removed if another grant path keeps it alive.

### 9.1. Example: Moving from Support to Finance

Suppose Nam was in support with:

- `ticket:read-team`.
- `ticket:reply`.
- An incident exception `customer:export-all`, now expired.
- Read access to a support dashboard via direct share.

When Nam moves to accounting, target permissions include:

- `invoice:read` in tenant A.
- `invoice:create-draft` in tenant A.
- Invoice approval **not yet granted** absent approval and SoD checks.

Mover must handle the support role, expired export exception, and dashboard share. Removing only the IdP `support-team` group leaves **app-level exceptions or ACLs** active.

### 9.2. Approved Handover Access

Occasionally old permissions are needed for three days during handover. Grant a **narrow exception**:

```yaml
exceptionId: EX-2207
subjectId: P-2031
permission: ticket:read
scope:
  projectId: SUPPORT-LEGACY
validUntil: "2026-12-10T10:00:00Z"
businessJustification: "Handover of open tickets"
approvedBy: SUPPORT_DATA_OWNER
```

Crucially, old permissions **must never stay open indefinitely** due to a handover request. Require an end date, approver, usage tracking, and verified revocation.

### 9.3. SoD Across Combined Old and New Roles

Role transfers can accidentally create toxic combinations. For example, a former vendor-creator moves to payment approval while retaining vendor-editing rights.

PoLP requires removing unneeded permissions; **SoD** adds checks blocking conflicting role or action combinations. Both should run on Mover events and special entitlement requests.

## 10. PoLP in Leaver: No Duties, No Access

When work relationships or contracts terminate, associated permissions must be revoked per policy. Examine **every access path**, not just IdP roles:

| System / Access Path | What to Reconcile |
| --- | --- |
| IdP / SSO | Lock login, handle sessions/refresh tokens per platform capability. |
| SaaS applications | Deprovision accounts, groups, entitlements, and local roles. |
| Cloud infrastructure | Remove roles, policy bindings, user keys, and console/API access. |
| Databases / APIs | Revoke local accounts, credentials, and dedicated grants. |
| Git / CI/CD | Personal Access Tokens, SSH keys, repository and runner access. |
| Files and shared resources | ACLs, share links, ownership, and legacy project permissions. |
| Background tasks | Delegated job authorizations and queued data exports. |
| Privileged identities | PAM/JIT grants, break-glass, and related admin sessions. |

**SCIM `active: false` does not prove all sessions or standalone API keys are revoked.** Complete Leaver status requires confirmation from each in-scope target application.

### 10.1. Measuring the Residual Access Window

If access expires by policy at 18:00 yet an app confirms denial at 18:07, a 7-minute window must be recorded. Reducing lag depends on risk and platform:

- Timely status updates in source systems.
- Reliable JML event delivery and priority handling for emergency locks.
- Lowering provisioning lag or using direct revocation paths where needed.
- Revoking/invalidating sessions and tokens per available mechanisms.
- Reconciling and alerting on unconfirmed targets.
- Setting tighter latency thresholds for high privileges than routine access.

Never alter the "must revoke at" timestamp to "command sent at" to hide latency.

## 11. Time-Bounded Permissions and Just-in-Time

**Standing privileges** that stay active continuously create long exposure windows. For rare or high-impact tasks, **Just-in-Time (JIT)** shrinks **the duration privileges are actually enabled**.

Illustrative JIT workflow:

```mermaid
flowchart LR
    Q[Task request] --> V[Verify identity and need]
    V --> A[Risk-based approval]
    A --> G[Grant time-bounded role or permission]
    G --> U[Perform task]
    U --> X[Expire or revoke early]
    X --> C[Reconcile permissions and sessions]
    C --> L[Audit]
```

For example, an engineer needs only to **restart one production service** for an incident:

```json
{
  "requestId": "access-4382",
  "subjectId": "P-2031",
  "permission": "service:restart",
  "resource": "payments-api-prod",
  "reason": "INC-2026-0098",
  "validFrom": "2026-12-05T08:00:00Z",
  "validUntil": "2026-12-05T08:30:00Z",
  "approvalStatus": "APPROVED"
}
```

At `validUntil`, **PAM/IAM and the target system must truly terminate the privilege**. If a shell session, credential, or token continues working after the role displays "expired," time-bounded PoLP has not been achieved.

### 11.1. Just Enough Access (JEA)

**JEA** limits **the set of operations**; **JIT** limits **duration**. Combining both is far more effective than granting full admin rights for 30 minutes.

Example:

- **Inappropriate:** granting `CLOUD_ADMIN` across all projects to restart one service.
- **More appropriate:** granting restart permission solely on service X, in the specified production environment, for 30 minutes, with an approval trail.

When platforms offer only coarse roles, consider intermediary controls (PAM, scoped task APIs, operational runbooks) rather than accepting unrestricted high roles.

### 11.2. Break-Glass as a Controlled Exception

Emergency accounts may need broad access to restore systems when normal controls fail. PoLP still applies at the **minimum needed for emergencies**, combined with:

- Clear custodianship and invocation criteria.
- Immediate alerts and access logging.
- Credential custody and handover procedures.
- Time/scope bounds where feasible.
- Post-incident audit and secret rotation as needed.
- Periodic reviews to prevent emergency accounts from becoming routine admin accounts.

## 12. Privileged Accounts and Infrastructure Administration

Privileges often carry wide blast radius: altering IAM policies, minting credentials, accessing bulk data, deleting resources, or disabling auditing.

A key practice is **separating administrative tasks from daily work**. For instance, admins use personal identities for email and documents, and controlled privileged accounts/workflows for infrastructure changes.

| Access Tier | Illustration | How to Reduce Privilege |
| --- | --- | --- |
| System state read | Viewing needed logs, metrics | Read-only roles, scoped by namespace/project. |
| Operational actions | Restarting services, rolling back deployments | Dedicated permissions, specific resource scope, JIT where suitable. |
| App administration | Managing users/groups for one app | Scoped to tenant/app, separate sensitive approvals. |
| Platform administration | Editing IAM policies, production infra | Strong MFA, PAM/JIT, detailed auditing, and SoD. |
| Emergency | Restoring control during outages | Break-glass with monitoring and post-audit. |

Operations must know **which broad roles are granted continuously** and whether they can be decomposed into task-specific roles. Usage frequency aids design, yet never blindly strip rare permissions if approved critical duties (e.g., disaster recovery) depend on them.

## 13. PoLP for Service Accounts and Workload Identities

Non-human identities pose significant risk because they operate automatically, exist in large numbers, and sometimes store long-lived credentials. **Workload identities** should have **dedicated permissions, resources, environments, and owners**, rather than sharing broad privileged credentials.

### 13.1. Reporting Job Example

A job `billing-reporter-prod` needs to:

- Read approved invoice tables.
- Write to one production reporting bucket.
- Send completion notices to a job queue.

The job **does not need** to read all secrets, edit IAM policies, administer whole databases, or delete other buckets.

| Component | Overly Broad Design | PoLP Design |
| --- | --- | --- |
| Database | Database-wide superuser | Read-only on required schemas/tables. |
| Object storage | Read/write/delete all buckets | Put into specific reporting bucket/prefix; add read only if needed. |
| Message queue | Admin across all queues | Publish only to the designated queue. |
| Identity | API key shared across services | Dedicated workload identity authenticated per environment. |
| Credential | Long-lived secret in config | Prefer short-lived credentials/federation where supported. |

### 13.2. Service Accounts Need Owners and Lifecycles

Each non-human identity should have:

1. **An accountable owner** and owning system/service.
2. Business purpose, resource list, and permissions.
3. Environment: dev, test, staging, production.
4. Credential management and expiration policy.
5. Permission review schedule and retirement workflow when the workload stops.
6. Ownership-transfer procedure when custodians leave the team.
7. Evidence that target systems enforce the scope.

**Owner Leaver does not always mean immediately shutting off the service account**, as that could disrupt live services. Instead, trigger ownership transfer and review of permissions, credentials, and purpose; retire accounts lacking valid owners or workloads.

### 13.3. CI/CD and Automation

A deployment pipeline should hold rights only for the environment/service it deploys. Never share one admin secret between PR build pipelines and production deploys.

Example split:

- Test job: read source and run tests in sandbox.
- Build job: read dependencies, push artifacts to a designated registry.
- Staging deploy job: deploy staging.
- Production deploy job: operate on specific production resources with approvals and trusted pipeline identity.
- Credential rotation job: dedicated access to target secrets, never granted to every job.

Separating identities also lets audits identify **which job used which permission**, limiting blast radius if a pipeline is compromised.

## 14. Least Privilege in Cloud and Databases

In cloud IAM, permissions apply at **organization, account/subscription, project, resource group, namespace, or individual resource** levels. Parent-level grants can cascade to child resources depending on the platform.

### 14.1. Avoid Assigning Too High in the Hierarchy

Examples:

- Engineer managing one app: grant rights at the **project/service** level where supported.
- Job reading one object prefix: do not grant list, delete, and edit across all buckets.
- App reading one secret: do not grant read over the entire secret store.
- Analyst needing aggregated data: do not grant DBA or access to all tables.

Check **permissions via groups, role inheritance, resource policies, and trust relationships**. An identity with no direct policy can still inherit high privileges through another role.

### 14.2. Databases

An illustrative SQL example of scoped read access:

```sql
-- Illustrative syntax for RDBMS supporting roles and GRANT.
CREATE ROLE reporting_reader;
GRANT SELECT ON finance.invoice_summary TO reporting_reader;
-- Do not grant INSERT, UPDATE, DELETE, or admin privileges.
```

Syntax, role inheritance, and schema/table scoping vary by database engine. **`GRANT SELECT` on a table** does not ensure a user sees only their tenant's rows; add **row-level security, filtered views, or application-level checks** where needed.

### 14.3. Sensitive Data in APIs

Do not lump together under one `user:read` permission:

- Viewing display name and public info.
- Viewing internal contact details.
- Viewing sensitive attributes.
- Bulk exporting the user directory.

Separating permissions by **sensitivity and bulk-export capability** prevents helpful features from inadvertently opening data exfiltration paths.

## 15. Lifecycle of an Exception Access Request

Beyond baseline roles, enterprises always encounter non-routine requests. To preserve PoLP, every exception should be a **governed entitlement**.

```mermaid
flowchart LR
    Q[Request: subject/action/resource/time] --> P[Policy + SoD check]
    P --> A[Owner / approver review]
    A --> G[Provision in target system]
    G --> V[Readback effective permissions]
    V --> U[Monitor usage]
    U --> R[Review / expire / Mover / Leaver]
    R --> X[Revoke and verify]
```

Fields to capture in request records:

| Data Group | Contents |
| --- | --- |
| **Who** | Subject ID, relationship type, and owner. |
| **What** | Specific permission/action. |
| **Where** | Application, environment, tenant, project, or resource. |
| **Why** | Ticket, project, assignment, or approved justification. |
| **How long** | Start time, expiration time, or end condition. |
| **Who approved** | Resource/data owner, manager, or authorized approver. |
| **Enforced?** | Provisioning status and readback in target app. |
| **How revoked** | Expiration mechanism, JML event, handling owner, and evidence. |

**Approvals must match risk.** Reading routine internal docs may belong in baseline; modifying IAM policies or accessing broad sensitive data may warrant data-owner sign-off, step-up auth, and short expiration.

### 15.1. Are Standing Permissions Always Wrong?

No. Baseline entitlements needed throughout a role—such as a support agent accessing the ticketing system—are expected. PoLP does not require 15-minute timeouts on every permission; it requires **access aligned with current duties** and revoked when role or relationship changes.

Distinguish **routine ongoing baseline access** from **powerful short-lived exception privileges**.

## 16. Enforcing PoLP in APIs and Backends

A UI that merely hides features is not a strong authorization control. Backends must validate each action on the specific resource.

Invoice approval service example:

```java
// Java pseudocode: illustrative class/method names, framework-agnostic.
void approveInvoice(VerifiedPrincipal principal, String invoiceId) {
    Subject actor = subjectStore.loadActive(principal.subjectId());
    Invoice invoice = invoiceStore.load(invoiceId);

    if (actor == null || invoice == null) {
        throw new AccessDeniedException();
    }

    AuthorizationContext context = policyContext.forInvoice(actor, invoice);
    authorization.requirePermission(
        actor,
        "invoice:approve",
        invoice,
        context
    );

    if (!actor.tenantId().equals(invoice.tenantId())) {
        throw new AccessDeniedException();
    }
    if (invoice.amount().compareTo(actor.approvalLimit()) > 0) {
        throw new AccessDeniedException();
    }
    if (invoice.createdBySubjectId().equals(actor.id())) {
        throw new AccessDeniedException(); // Dynamic SoD.
    }
    if (!invoice.status().equals("PENDING")) {
        throw new AccessDeniedException();
    }

    invoiceStore.approveWithConcurrencyCheck(invoice, actor.id());
    audit.log(actor.id(), "invoice:approve", invoice.id(), "SUCCEEDED");
}
```

This illustrates how **action permissions must pair with scope and business rules**. Production code must verify principal/token issuer, audience, signature, and expiry; audit denials too; and perform permission checks and mutations with consistency preventing **TOCTOU** races.

### 16.1. Common PoLP Failures Creating Access Vulnerabilities

- **BOLA/IDOR:** holds `document:read` without checking whether the document ID is in scope.
- **Broken Function Level Authorization:** read-only user calls an admin API whose endpoint omitted role checks.
- **Mass assignment:** user alters restricted fields like `isAdmin` or `ownerId` via request body.
- **Unscoped export:** detail API filters by tenant while export API runs under a database-wide service account.
- **Confused deputy:** privileged service uses its own broad rights to fulfill an out-of-scope user request.
- **Stale permission cache:** role removed yet API keeps honoring cached `ALLOW` decisions.
- **Unprotected internal paths:** batch/job endpoints skip policy because "only called internally."

Reduce risk with a **trusted policy enforcement point**, business-layer authorization checks, object-level verification, and explicit negative tests.

### 16.2. Delegation Principle for Intermediary Services

If API A is called by a user and then calls API B using a service identity, B must know **on whose behalf it acts and within what delegated scope** when policy demands it. Never escalate a read-only user call into a write via API A's service privileges.

Depending on architecture, use scoped token exchange/delegation or pass signed, verified delegation context between services. Correctness relies on **trusted context sources and B enforcing authorization**, never a client-supplied `userId` field.

## 17. Access Reviews and Proving Access Is Still Needed

**Access review / access certification** is where owners verify who still needs which access. Reviews must go beyond "does this person still work here?"

An effective review cycle includes:

1. Extract **entitlements and effective permissions** from in-scope apps, IdP, databases, cloud, and PAM tools.
2. Link each grant to **subject, role, resource, owner, grant source, and timestamps**.
3. Flag privileged grants, direct grants, exceptions, dormant permissions, and overdue items.
4. Owners attest **current business need**; request manager context if unclear.
5. Revoke unneeded access or narrow scope; reconcile outcomes.
6. Record decisions, attestor, completion timestamps, and justifications for retained sensitive access.

### 17.1. Should Unused Permissions Be Auto-Revoked?

**Usage telemetry** is a strong signal for spotting unnecessary access. However, valid tasks can occur rarely—incident recovery, year-end close, disaster recovery, or standby system operations.

Before auto-revoking based on "unused for 90 days," identify **task, business frequency, owner, and re-request path**. For sensitive admin access, inactivity is often a great reason to migrate from standing privilege to JIT.

### 17.2. Why Must Roles and Entitlements Have Owners?

Without an owner, nobody has solid grounds to decide whether access should persist. A catalog should answer:

- What actions does this entitlement enable?
- Does it affect sensitive data or production?
- What scope does it grant?
- Who is authorized to approve it?
- Which job duties require it?
- When is it reviewed and under what criteria is it revoked?

## 18. End-to-End Example: An Employee Changes Roles and Leaves

Suppose **Lan** works in customer support in tenant A, transfers to system operations, and later resigns. Systems include HRIS, IdP, SSO, SaaS ticketing, cloud, and SCIM.

### 18.1. Joiner Stage

Initial job needs:

| Entitlement | Grant? | Reason |
| --- | --- | --- |
| `ticket:read-assigned` | **Grant** | Read assigned tickets. |
| `ticket:reply` | **Grant** | Reply to team's customers. |
| `ticket:export-all` | **No** | Not required for duties. |
| `cloud:admin` | **No** | Outside support role. |
| `identity:manage-users` | **No** | No user-management duty. |

Permissions are governed via roles and scope. SSO login does not automatically widen in-app access.

### 18.2. Mover Stage

Lan transfers to operating service X. Delta to process:

- **Revoke** ticket reply access and unrelated direct shares.
- **Retain** read access to legacy tickets for two days only if handover is approved, project-scoped, and auto-expiring.
- **Grant** log read access for service X and routine operational actions.
- **Do not grant standing** cloud-wide admin; use JIT to restart service X during incidents.
- **Check SoD** and reconcile local roles, nested groups, and existing session tokens.

If Lan previously held a special ticket-export right inside the SaaS app, removing the IdP role may **fail to remove that local entitlement**. Detect and confirm revocation directly in the app.

### 18.3. Leaver Stage

HRIS announces termination at 18:00:

1. IdP blocks sign-in per policy.
2. SSO channels, sessions, and refresh tokens are handled per supported capability.
3. SaaS apps are deprovisioned via SCIM/APIs.
4. Cloud permissions, PATs, SSH keys, local accounts, and JIT rights are reviewed/revoked.
5. Owned resources transfer to new owners per workflow.
6. Each system confirms status; residual access triggers alerts and assigned remediation.

**Crucial takeaway:** PoLP is not judged solely by Lan holding a minimal role while active. It is judged by **maintaining and revoking the right permission set** across every lifecycle change.

## 19. Metrics for Evaluating PoLP

An IAM program needs metrics with explicit **denominators, system scope, and evidence sources**.

| Metric | Meaning | Things to Watch |
| --- | --- | --- |
| **Entitlements with owner rate** | Entitlements with an accountable owner / total in-scope entitlements. | Owners must remain active and genuinely accountable. |
| **Baseline-aligned grant rate** | Grants matching standard roles / total in-scope grants. | Baselines themselves must be reviewed; not all standard roles are inherently safe. |
| **Standing high-privilege count** | Active continuous high-risk privileges. | Track migration to JIT or scope reduction. |
| **Overdue exception count** | Expired entitlements still active. | Verify inside target systems. |
| **Mover cleanup completion rate** | Mover events with confirmed removal of unneeded access / total Mover events. | Check direct grants, ACLs, nested groups. |
| **Leaver revocation latency** | Time from cutoff until each system confirms block. | Do not confuse dispatch time with actual block time. |
| **Access review completion rate** | Access with owner decision and enforced outcome / total reviewed. | Clicking "certify" is incomplete if revoked items remain active. |
| **SoD conflict count** | Unresolved conflicting permission/action combinations. | Track both static and dynamic SoD. |
| **Ownerless service account count** | Non-human identities lacking an accountable party. | Prioritize high-privilege credentials. |
| **Out-of-scope test pass count** | Unauthorized API/cloud test scenarios still succeeding. | Control failure requiring investigation and fix. |

Metrics exist to **surface and improve controls**, not to chase pretty ratios by deleting legitimate business capabilities. Targets and SLAs should reflect specific risk.

### 19.1. What Should Grant and Revocation Logs Capture?

An entitlement event should trace:

- Subject ID, identity type, human or service owner.
- Permission, role/entitlement, resource scope, and policy version.
- Request source, business reason, and approval ID.
- Approver, effective time, expiration time.
- Target system and provisioning/readback outcome.
- Mover/Leaver event or revocation reason.
- Processing status, errors, retries, and completion confirmation time.

Never log passwords, full tokens, or secret credentials. Log access and retention must align with security, privacy, and audit policies.

## 20. Meaningful Least-Privilege Testing

PoLP testing must prove **legitimate access paths work** and **over-privileged paths are denied**.

| Case | Valid Request | Negative Control That Must Deny |
| --- | --- | --- |
| Support agent | Read assigned ticket | Read all tickets in another tenant. |
| Data-entry clerk | Create draft invoice | Approve an invoice they created. |
| Report viewer | View assigned team data | Bulk export company-wide without entitlement. |
| JIT admin | Restart service X within 30 min | Execute post-expiry or restart service Y. |
| Reporting service account | Read required tables | Drop database or read unrelated secrets. |
| Staging pipeline | Deploy staging | Deploy production with same credential. |
| Mover | Use new valid role | Use old permissions/ACLs slated for removal. |
| Leaver | No access post-cutoff | Use leftover tokens, sessions, PATs, or local accounts. |

### 20.1. Easily Overlooked Test Cases

1. **IDOR/BOLA:** swap resource ID in API while keeping the same role.
2. **Nested roles:** remove direct role while an inherited group still grants access.
3. **Bulk exports:** UI list filters properly while batch export job uses an admin service account.
4. **Background tasks:** permission revoked between job enqueue and execution.
5. **Stale tokens:** role removed at IdP while JWT `exp` has not elapsed.
6. **Out-of-band accounts:** app holds local roles unmanaged by SCIM.
7. **Cross-environment:** staging credential accesses production.
8. **Expired approvals:** JIT shows expired yet open shell session/API key keeps working.
9. **New hires:** cloning permissions from a predecessor carrying old exceptions.
10. **Resource shares:** files or repositories retain direct share permissions post-Mover.
11. **Out-of-order events:** stale `ACTIVE` event must not restore access revoked by newer Leaver.
12. **Missing policy data:** permission lookup failure must not default to ALLOW for sensitive actions.

## 21. Common Anti-Patterns

| Anti-Pattern | Harm | Remediation |
| --- | --- | --- |
| Giving everyone `ADMIN` for convenience | Huge blast radius, poor accountability. | Task-based baseline roles, JIT for exceptions. |
| "Clone the previous employee's access" | Copies exceptions and residual access. | Compare standard roles against actual duties first. |
| Only adding permissions on transfer | Accumulates privilege creep. | Compute desired delta and revoke legacy grants. |
| Org-wide role when one project suffices | Exposes unrelated resources. | Narrow scope; use ABAC/ACLs appropriately. |
| Checking permissions only in UI | Direct API calls bypass limits. | Enforce server-side per resource. |
| Trusting client-sent role/tenant | Users elevate scope or roles. | Read from verified tokens and trusted attribute stores. |
| JIT fails to revoke on target system | Temporary rights become permanent. | TTLs, session revocation, readback, alerting. |
| Service accounts sharing admin secrets | Hard to trace, wide blast radius. | Separate identity per workload, scope, and environment. |
| Treating SSO/SCIM as full revocation | API keys, sessions, and local roles persist. | Reconcile every actual access path. |
| Rubber-stamping access reviews | Unneeded access persists. | Require owners to justify need and execute revocations. |
| Ownerless entitlements | No basis to approve or retire access. | Catalog with owners, purpose, and review cadence. |
| Cutting privileges blindly | Breaks apps or forces emergency re-grants. | Analyze tasks, logs, scope, and run regression tests first. |

## 22. Case Exercises

### Exercise 1 – Overly Broad Access Across Projects

Mai operates one service in Project Alpha. IAM currently grants `PROJECT_ADMIN` at the organization level, allowing management of Project Beta and Gamma as well.

**Question:** What changes align with PoLP?

**Hint:** List actions Mai genuinely needs, scope access to Project Alpha or the specific service where supported, move rare privileged tasks to JIT, and verify access to other projects is denied.

### Exercise 2 – Mover and Residual Access

An transfers from audit to operations. IAM removes the audit group in the IdP, yet An can still read a sensitive dashboard due to a prior direct share.

**Question:** Why was removing the group insufficient? How should post-verification work?

**Hint:** Effective permissions included an ACL grant path. Query permissions in the app/dashboard, compare against desired access, remove the share, and verify read attempts now fail.

### Exercise 3 – Rarely Used Engineer Privilege

An engineer restarts production services a few times a month yet holds full admin rights 24/7. What PoLP solution fits?

**Hint:** Separate service-restart permission from full admin; use narrowly scoped JEA and JIT when needed, with approval, MFA, time bounds, logging, and post-expiry session/permission checks.

### Exercise 4 – Live Service Account

A daily reporting job holds `database:superuser` because of "past permission errors." It runs only `SELECT` queries. The owner resists changing it out of outage fears.

**Question:** How do we reduce privilege safely without breaking operations?

**Hint:** Identify exact queries, schemas/tables, environment, and dependencies; design a minimal read role; test in a matching staging environment, inspect meaningful permission errors, deploy carefully, and confirm job completion. Do not equate fear of disruption with genuine need for superuser.

### Exercise 5 – Token Active After Leaver

HRIS marks an employee `TERMINATED` and the IdP locks the account, yet an old token queries a private API for another 10 minutes.

**Question:** What lesson does this teach about PoLP and lifecycle?

**Hint:** Permission duration must be enforced at APIs/applications too. Evaluate token lifetimes, introspection/status checks, revocation mechanisms, and caches to shrink usable windows; measure from policy cutoff to actual denial.

### Exercise 6 – SoD in Payment Workflows

A team lead holds `payment:create` and `payment:approve` from past shift coverage, and can currently self-approve their own transactions.

**Question:** Is stripping one permission from the role always enough?

**Hint:** Unneeded permissions can be removed per PoLP; if business needs both capabilities in distinct situations, enforce **dynamic SoD** at the transaction level, optionally paired with JIT and independent approval. Permission controls and conflict controls are not identical.

## 23. Checklist for Applying PoLP in an IAM Program

- [ ] Every role/entitlement has a clear task description, owner, and scope.
- [ ] Joiner grants derive from reviewed baselines.
- [ ] Sensitive non-baseline access requires justification and separate approval.
- [ ] Permissions separate actions with differing impact tiers.
- [ ] Scopes appropriately bound tenant, project, resource, and environment.
- [ ] ABAC/relationships rely on attributes from authoritative sources.
- [ ] Mover recomputes desired access and removes all obsolete grant paths.
- [ ] Handover exceptions have expiration, narrow scope, and an owner.
- [ ] Leaver maintains a full inventory of apps and credentials to revoke.
- [ ] JIT/PAM privileges genuinely expire in target systems.
- [ ] Service accounts and workloads have dedicated owners, purposes, scopes, and environments.
- [ ] Direct grants, local roles, ACLs, and inherited groups are reconciled.
- [ ] Backends verify both permissions and specific object/resource rights.
- [ ] Negative tests cover exports, APIs, batch jobs, and cross-environment access.
- [ ] Access reviews record decisions and verify revocation execution.
- [ ] Audits trace grant paths, reasons, approvers, and target states.
- [ ] Metrics surface broad access, standing privileges, overdue grants, and privilege creep.

## 24. Key Takeaways

**The Principle of Least Privilege** asks not just "which permissions does this person hold?" but **"does this person need that permission, on that exact resource, under those exact conditions, for that exact duration?"** Effective permissions must reflect **current** duties, encompassing groups, inherited roles, ACLs, JIT, and local app roles.

In identity lifecycle management, **Joiner** grants justified initial access, **Mover** strips old-role access and grants new access, and **Leaver** revokes every path when relationships end. **RBAC/ABAC** express policy, **IdP/SSO** support identity and authentication, **SCIM/API provisioning** syncs accounts, **PAM/JIT** bounds privileges, and **in-app enforcement plus post-revocation readback** verify real-world compliance.

A simple litmus test for any grant is: **"If we remove this permission, which specific legitimate task breaks? If it is still needed, how tightly can we constrain its action, scope, duration, and usage conditions?"**
