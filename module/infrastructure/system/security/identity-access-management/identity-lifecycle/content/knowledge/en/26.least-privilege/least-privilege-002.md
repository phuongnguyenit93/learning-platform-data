# Least Privilege: Granting Just the Needed Capabilities, Within the Right Scope and Time

A customer support agent only needs to read contact details and update support ticket statuses; they do not need to view payroll or change administrative settings. A notification service only needs permission to read events to send, not an administrative account for the entire database. When an employee moves to another department, old permissions must be reviewed and revoked rather than kept "just in case they are needed later."

These examples illustrate the **principle of least privilege**: **each identity, process, or component should be granted only the permissions necessary to perform a legitimate task, within the required scope and duration**. This principle is not only for administrators; it applies from new accounts, business roles, APIs, servers, and pipelines to SaaS applications.

This lesson belongs to the **Least privilege** chapter, topic **Least privilege** (*Quyền tối thiểu*), in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module focuses on **Joiner–Mover–Leaver (JML)** identity lifecycle management: verification, account creation, access provisioning, review, and revocation upon role changes; while connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing residual access.

After this lesson, learners can:

- Explain least privilege along **subject, action, resource, scope, context, and time**.
- Distinguish **authentication, authorization, role, permission, entitlement, account, session, and token**.
- Design access provisioning via **RBAC, ABAC, approvals, Separation of Duties (SoD), Just-in-Time (JIT), and Privileged Access Management (PAM)**.
- Apply least privilege in **Joiner, Mover, Leaver**, and for **service accounts/workload identities**.
- Identify **privilege creep, orphaned accounts, overly broad roles, direct permissions, inherited permissions, and residual sessions/tokens**.
- Reconcile actual permissions across IdP, directories, SCIM, applications, and APIs; establish metrics, alerts, and audit evidence.

## 1. What is least privilege?

**Least privilege** is a security design and operational principle under which a user, technical account, or process **holds only the privileges required for an authorized task, no more and no longer than necessary**.

Examples:

| Legitimate need | Appropriate permission | Over-privileged permission |
| --- | --- | --- |
| Support agent views assigned tickets. | `ticket.read` scoped to team tickets. | `ticket.admin` across the entire organization. |
| Accountant reads a unit's reports. | `report.read` within unit scope. | Permission to export all financial data across all companies. |
| Application sends notification emails. | Permission to send mail per approved templates/addresses. | Mailbox administration across all employees. |
| Backup job reads designated data. | Read-only on backup source; write on storage target. | Delete or create admin users on the data source. |
| Engineer deploys an application release. | Deploy to approved service/environment during task window. | Standing admin across the entire cloud account. |

There is no single "least" permission set for all organizations: **required permissions depend on the task, resource scope, system, and timing**. A permission valid today may no longer be valid after a Mover or Leaver event.

### 1.1. Least privilege is not blindly "as little as possible"

If granting too few permissions prevents users from doing their work and forces them to share administrative accounts to get around blocks, the system can become less secure. The goal is **enough permission to complete approved work**, paired with a transparent request/adjustment mechanism when duties change.

This requires balancing:

1. **Security:** reducing abuse potential and blast radius if an account is compromised.
2. **Availability:** legitimate work can still be performed.
3. **Traceability:** knowing who was granted permission, why, and with what outcome.
4. **Revocability:** permissions without continuing need must be removed on time.

## 2. Dimensions of least privilege

Reducing the number of roles alone is insufficient. Minimization must happen across **multiple dimensions simultaneously**:

| Dimension | Question | Minimization example |
| --- | --- | --- |
| **Who – subject** | Who truly needs the permission? | Only approved individuals, not an entire department if only one team needs it. |
| **What – action** | Allow read, write, approve, delete, or administer? | Read only, not write/delete. |
| **Where – resource** | On which project, tenant, namespace, or data? | Only buckets belonging to Project A. |
| **When – time** | How long can the permission be used? | 45 minutes during deployment instead of standing admin. |
| **Under which conditions – context** | Strong authentication, device, user status, risk? | Require phishing-resistant MFA before using special privileges. |
| **Through which path – access path** | Are there secondary accounts or non-SSO apps? | Narrow local/API permissions too, not just IdP groups. |
| **Delegation – re-granting ability** | Can the holder delegate to someone else? | Do not allow assigning admin roles or creating broad API keys unnecessarily. |

A role named `read-only` can still **fail least privilege** if it allows reading all records across every tenant. Conversely, `write` on a very narrow resource scope may be necessary for a legitimate task.

### 2.1. Distinguishing access, privilege, and scope

- **Access**: ability to reach a system or resource.
- **Permission**: an allowed action on a resource, such as `invoice.read`.
- **Privilege**: a form of permission with significant capability, typically administrative operations or expanded impact, though exact terminology varies by system.
- **Entitlement**: a permission represented in a specific system, such as a role, group, scope, policy binding, or local grant.
- **Scope**: the resource/context boundary to which a permission applies.

In IAM design, **`user can sign in` is different from `user may read finance report` and different from `user may administer finance system`**.

## 3. Authentication and authorization are two separate layers

**Authentication** answers: "Has the principal proven a valid identity?". **Authorization** answers: "Is this principal allowed to perform this action on this resource at this time?".

For example, an employee signs in successfully via IdP and passkey yet is still denied the record-delete function. That may be **least privilege working properly**, not a login error.

| Component | Role | Limitation |
| --- | --- | --- |
| **IdP / MFA** | Authenticates identity and sign-in conditions. | Successful MFA does not grant every entitlement in applications. |
| **SSO / SAML / OIDC** | Transfers authentication assertions to relying apps. | A valid token does not mean roles are still right after Mover. |
| **Directory / Group** | Stores accounts and memberships. | Membership does not always equal effective API permissions. |
| **SCIM / provisioning API** | Creates, updates, and disables accounts and groups in apps. | HTTP 200 does not prove all old sessions/roles were revoked. |
| **RBAC / ABAC** | Expresses access decisions and conditions. | Must be enforced at the resource; a right policy fails if PEP is bypassed. |
| **PAM / JIT** | Manages privileged access by time/session. | Permissions must be verified revoked when the task ends. |

**Least privilege must be enforced where resources are actually used**, not only in the sign-in interface.

## 4. Related principles: Default deny, Need-to-know, and SoD

Least privilege usually works alongside other principles:

| Principle | Contribution | Difference from Least privilege |
| --- | --- | --- |
| **Default deny** | Deny if no valid grant condition matches. | Defines default behavior; Least privilege defines the needed set when permitted. |
| **Need-to-know / Need-to-use** | Access only data/functions needed for duties. | Emphasizes business need and information scope. |
| **Separation of Duties (SoD)** | Prevent one individual from holding conflicting steps/rights. | Even a small role can conflict with another role. |
| **Zero Trust** | Do not implicitly trust by network location; verify identity, context, and permissions continuously as appropriate. | Overall approach; Least privilege is a core component. |
| **Defense in depth** | Multiple independent control layers reduce risk. | Layered defense complements permission restriction. |
| **Just-in-Time (JIT)** | Activate permissions only when needed for a limited time. | Implements the time dimension of Least privilege. |

### 4.1. SoD example

A person is separately assigned `vendor.create` and `payment.approve`; each permission looks small. Together, they could allow the person to create a vendor and approve payments to that same vendor. **Individual permissions may appear minimal, yet their combination can be unsafe.**

Therefore, check the **effective permission set**, inherited roles, and SoD rules before approving an assignment.

## 5. Designing permissions by subject – action – resource – time

An assignment should carry enough metadata to verify:

~~~json
{
  "assignmentId": "asg-9012",
  "subjectId": "person-1042",
  "engagementId": "EMP-5812",
  "applicationId": "expense-portal",
  "permission": "report.read",
  "resourceScope": {
    "tenantId": "tenant-a",
    "departmentId": "FINANCE"
  },
  "approvalRef": "APR-501",
  "effectiveAt": "2026-12-01T08:00:00+07:00",
  "expiresAt": "2027-01-01T00:00:00+07:00",
  "status": "APPROVED"
}
~~~

This is an **illustrative internal data model**, not a mandatory SCIM/RBAC/OIDC schema. IDs and timestamps are fictional. Implementations need an authoritative source of permission ownership, a way to distinguish **APPROVED** from **PROVISIONED/VERIFIED**, and policies for handling multiple assignment sources for one person.

### 5.1. Distinguishing approval from activation

Common milestones:

1. **RequestedAt:** user/manager requests the permission.
2. **ApprovedAt:** owner grants business approval.
3. **EffectiveAt:** permission is eligible to take effect.
4. **ProvisionedAt:** role creation/update command at target is recorded.
5. **VerifiedAt:** system has reconciled actual permissions.
6. **ExpiresAt:** deadline when permission must be revoked or re-evaluated.
7. **RevokedVerifiedAt:** confirmation that target system no longer has the permission.

**Being approved does not mean the permission is already active**, just as **sending a revoke command does not mean access capability is gone**.

## 6. Starting from job duties and a role catalog

To apply Least privilege at enterprise scale, IAM needs to know what tasks each person/team **performs** and what **permissions** each application exposes.

### 6.1. Role catalog

| Field | Meaning |
| --- | --- |
| **roleId** | Durable role identifier in a system namespace. |
| **purpose** | Specific business duty supported by the role. |
| **permissionSet** | Effective permissions, including inherited rights. |
| **resourceScope** | Tenant, project, environment, data region, or resource. |
| **roleOwner** | Person/team accountable for the role and business impact. |
| **eligibilityPolicy** | Eligibility rules, worker types, and JML state. |
| **approvalPolicy** | Approvers or approval flow based on risk. |
| **sodConstraints** | Roles/permissions that cannot be combined. |
| **defaultDuration / maxDuration** | Durations aligned with sensitivity. |
| **provisioningMapping** | How to deploy to directory groups, SCIM, app roles, or APIs. |
| **reviewAt / version** | Review schedule and role definition version. |

A role named `FinanceUser` provides insufficient information for approval. Reviewers need to know whether it allows reading, editing, exporting data, approving disbursements, or administering configuration.

### 6.2. Distinguishing business role and technical role

A **business role** describes a job function (e.g., invoice approver). A **technical role** represents application entitlements (e.g., `invoice.approve` on SaaS A). One business role may map to multiple technical entitlements across multiple applications.

~~~text
Business role: Finance report reader
    |
    +--> IdP group: grp-finance-reports
    +--> SaaS A: application role = report-reader
    +--> API B: scope = reports.read, tenant = A
    +--> Storage C: read-only under prefix /finance/approved/
~~~

**Do not treat a single IdP group as sufficient to verify every target role.** Each application has its own authorization model.

## 7. RBAC: assigning small, scoped roles without unintended inheritance

**Role-Based Access Control (RBAC)** groups permissions by role, reducing manual per-user permission grants. However, Role-Based **does not automatically** mean Least privilege.

### 7.1. Avoiding overly broad roles

| Initial role | Problem | Narrower design |
| --- | --- | --- |
| Tenant-wide `admin` | Bundles user management, data, billing, and configuration. | `user-support-admin`, `billing-reader`, `config-operator` by need. |
| `data-editor` across all projects | Unbounded across environments and datasets. | `project-a-data-editor` in a single tenant/environment. |
| Company-wide `engineering` | Large department with diverse needs. | Roles by team/workload and project scope. |
| `all-employees` reading sensitive docs | Overly broad birthright grant. | Owner-approved groups or ABAC by classification. |

### 7.2. Role hierarchy

In a **role hierarchy**, a higher-level role may inherit permissions from lower-level roles:

~~~mermaid
flowchart TD
    A["finance-admin"] --> B["finance-editor"]
    B --> C["finance-reader"]
    C --> D["report.read"]
    B --> E["report.update"]
    A --> F["access.manage"]
~~~

When assigning `finance-admin`, the **effective permission set** including inherited permissions must be computed. Changing permissions on `finance-reader` can also expand permissions for principals holding higher roles. Impact analysis across all assignments is needed before modifying the role catalog.

### 7.3. Risk of role explosion

Splitting roles too finely can produce thousands of unmanageable roles. Instead of creating a separate role for every combination of user/project/function, use **clearly scoped functional roles + scope/ABAC**. The goal is **accurate yet reviewable permissions**, not maximizing role count.

## 8. ABAC: narrowing permissions by attributes and context

**Attribute-Based Access Control (ABAC)** evaluates attributes of the subject, resource, action, and environment.

Example:

~~~text
PERMIT report.read if:
    subject.lifecycleState == ACTIVE
    AND subject.departmentId == resource.ownerDepartmentId
    AND subject.approvedDataLevel >= resource.classificationLevel
    AND action == read
    AND environment.authStrength meets requiredStrength
~~~

Illustrative pseudocode. Ordering of `approvedDataLevel` must be explicitly defined; do not compare classification strings alphabetically. Authoritative sources for `departmentId`, `classificationLevel`, and `authStrength` must be verified.

### 8.1. RBAC and ABAC can be combined

RBAC states **what kinds of operations** a user may perform; ABAC further narrows **scope, time, tenant, and conditions**.

Example:

~~~text
User has role: report-reader
AND resource.tenantId == user.tenantId
AND resource.projectId IN user.approvedProjects
AND request.action == read
AND user.lifecycleState == ACTIVE
=> PERMIT
~~~

Do not let clients supply `user.tenantId` or `user.approvedProjects` to bypass policy. Attributes affecting authorization must be verified from authorized sources, paying attention to stale data after Mover/Leaver.

### 8.2. Policy Enforcement Point

A correct ABAC policy is insufficient if an API exposes a call path that skips enforcement. The **Policy Enforcement Point (PEP)** must ensure every sensitive request goes through authentication and authorization for the exact **subject, action, resource, tenant, and time**. Checking permissions only in the UI does not stop direct API requests.

## 9. Privileged Access Management and Just-in-Time

Permissions to change security configurations, create users, manage keys, or delete production data require tighter control than standard business roles.

**Privileged Access Management (PAM)** helps govern administrative identities, sessions, credentials, and approvals. **Just-in-Time (JIT)** shortens the window during which special privileges exist.

### 9.1. Example: an engineer needs to fix production configuration

Instead of granting standing `production-admin`:

1. The engineer authenticates strongly with an appropriate method, prioritizing phishing-resistant auth for sensitive privileges.
2. They specify the **ticket, task, environment, and expected duration**.
3. The system verifies the person still has a valid working relationship and meets eligibility criteria.
4. The owner or policy grants risk-based approval and checks SoD.
5. PAM/JIT activates the **narrowest role** on the target system.
6. The administrative session is logged per policy; long-lived credentials are not distributed.
7. Privileges expire automatically or are revoked early upon completion, Leaver, or incident indicators.
8. The system re-checks **actual permissions and sessions** to confirm termination.

### 9.2. Just Enough Administration

**Just Enough Administration (JEA)** reduces the set of administrative commands/functions an operator can run in a given context. Rather than only shortening duration, JEA narrows the **operation set**.

Strong least privilege often combines all four:

- **Just Enough:** only the right commands/functions.
- **Just in Time:** only at the right time.
- **Just in Scope:** only the right resources/environment.
- **Just in Context:** only when authentication and risk conditions are satisfied.

### 9.3. Break-glass

Emergency accounts or break-glass mechanisms must be capable of recovering systems when normal authentication components fail, yet still require **an owner, activation procedure, storage controls, usage monitoring, and post-event review**. Emergency exceptions must never become standing admin rights for daily work.

## 10. Least privilege in Joiner: neither too early nor too broad

**Joiner** is the phase where an employee/contractor is verified and accounts are prepared. One common mistake is assuming that **once an account is created**, all job permissions should immediately be active.

### 10.1. A controlled Joiner workflow

1. HRIS or contract source confirms Person/Engagement, worker type, department, and Start date.
2. IAM/IGA binds a **stable subject ID**, checks for duplicates, and verifies identity.
3. Creates directory/IdP account; may **pre-provision** before start date while keeping status/scope constrained.
4. Computes narrow **birthright entitlements** from approved policy.
5. Non-baseline permissions go through manager/data owner/application owner approval as required by policy.
6. Checks SoD, scope, duration, MFA, and device conditions.
7. At `activationAt`, re-checks HRIS and current policy before activating.
8. Syncs via SCIM/API to each application and **reads back permissions**.
9. Records status evidence and any incomplete exceptions.

### 10.2. Preboarding and Start date

Suppose a record is created on Nov 20 with a Start date of Dec 01. Email/account preparation can happen on Nov 25; that **does not permit enabling production permissions on Nov 25**. If preboarding requires reading orientation docs, design a **dedicated preboarding role** with a very narrow scope, right recipients, and clear expiration.

**Start date is a business milestone**, whereas `createdAt`, `provisionedAt`, and `activatedAt` are distinct technical timestamps. Hiring delays or cancellations must alter expected permissions before provisioning jobs run.

### 10.3. Birthright access must be reviewed

An `all-employees` baseline role tends to expand over time. When a new app is added to the baseline group, **every Employee may gain new permissions** without an individual request. Therefore, default permissions require an owner, purpose, explicit permission set, sensitive-data assessment, and review cycle.

## 11. Least privilege in Mover: preventing privilege creep

**Mover** is a change in position, department, manager, project, duty, or engagement type. **Privilege creep** occurs when new permissions are granted without revoking old ones, causing privileges to accumulate over time.

### 11.1. Example: Sales → Finance

| State | Before Mover | Target after Mover |
| --- | --- | --- |
| **Department** | SALES | FINANCE. |
| **Business role** | sales-representative | finance-report-reader. |
| **App group** | sales-customers-editors | finance-reports-readers. |
| **Visible data** | Customers in Sales scope | Approved Finance reports. |
| **Permissions to revoke** | No change yet | `sales-customers-editors` and old local grants. |
| **Sessions/tokens** | May carry Sales claims | Must consider revoking/re-checking permissions. |

### 11.2. Recompute desired state, don't just add

~~~text
expected = evaluateCurrentRoleAndAttributePolicy(subject, effectiveAt)
actual   = readEffectiveAccessAcrossTargets(subject)

toGrant  = expected - actual
toRevoke = actual - expected

processRevocationsAndGrantsWithControls()
verifyEffectiveAccessAtEachTarget()
~~~

This is only a **conceptual processing model**. Actual permissions also depend on **role hierarchy, nested groups, direct permissions, sessions, and multiple assignment sources**. Do not delete a permission if another valid basis remains, unless lifecycle policy (e.g., Leaver) requires blocking all access.

### 11.3. Two directions of Mover

- **Grant the right new permissions:** Finance reader approved and effective on schedule.
- **Revoke old permissions:** Sales writer and app/local/API permissions no longer justified.

Checking only that "Finance reader can log in" without verifying that "Sales writer is denied" can leave residual access behind.

### 11.4. Manager change does not auto-grant sensitive data

A new manager may receive approval permissions for certain organizational requests, which does not automatically mean permission to view all subordinate data. **Scope of responsibility, effective relationships, SoD, and data owner approval** must be checked. In particular, pending approval workflows must be handled per policy when managers change.

## 12. Least privilege in Leaver: closing every remaining access path

**Leaver** is the phase of ending a relationship and revoking access capabilities. At this point, least privilege typically requires **no remaining active business permissions** for the ended engagement, aside from explicitly governed legal/regulatory exceptions that do not grant active access to the departed individual.

### 12.1. Revocation chain

~~~mermaid
flowchart TD
    A["HRIS / contract emits Leaver<br/>subject + engagement + effectiveAt"] --> B["IAM / IGA verifies source<br/>and current state"]
    B --> C["Disable IdP/directory<br/>prevent new sign-ins"]
    B --> D["Revoke Groups, Roles,<br/>direct entitlements in apps"]
    B --> E["SCIM / API deprovision<br/>local accounts"]
    B --> F["Revoke sessions, tokens,<br/>PAT/API keys within scope"]
    B --> G["Transfer workload ownership<br/>and handle delegated access"]
    C --> H["Target-by-target reconciliation"]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I{"Access verified<br/>revoked?"}
    I -->|"Yes"| J["REVOKED_VERIFIED<br/>Audit"]
    I -->|"No"| K["Exception + owner<br/>mitigation + SLA deadline"]
~~~

### 12.2. States that must not be conflated

| State | Proves | Does not prove |
| --- | --- | --- |
| **HRIS = TERMINATED** | The relationship has ended. | IdP/SaaS accounts are disabled. |
| **IdP account disabled** | New logins via IdP may be blocked. | Local passwords, app sessions, and API keys are revoked. |
| **SCIM active=false** | Provider received/applied account status per its semantics. | All tokens/PATs/private roles are invalidated. |
| **Group removed** | Membership in one system changed. | Direct roles or old tokens lost permissions. |
| **Application access denied verified** | Tested access path was denied. | All out-of-scope systems have been verified. |

**Do not mark Leaver complete merely because a disable call returned HTTP 200.** Track per-system outcomes, propagation lag, exceptions, and how long permissions remain actually usable.

### 12.3. Rehire and engagement-type changes

When a departed person is rehired or a Contractor becomes an Employee:

- Verify the same Person/subject if justified, but record a **new engagement**.
- Do not automatically re-enable all roles/credentials/approvals from the prior engagement.
- Compute permissions from current role, scope, and policy.
- Check secondary accounts, direct grants, and old groups before activation.
- Reconcile permissions at each application as a legitimate Joiner/Mover workflow.

## 13. Least privilege for service accounts and workload identities

Machine accounts often run long-term without daily interactive authentication, making them easy to overlook. Yet a service principal with a compromised credential can access data or APIs at massive scale.

### 13.1. Attributes to manage

| Attribute | Purpose |
| --- | --- |
| **principalId / workloadId** | Identifies technical identity and consuming application. |
| **ownerTeam** | Establishes team accountable for operations and access grants. |
| **environment / tenant** | Separates development, staging, and production. |
| **permissionScope** | Required APIs, resources, and actions. |
| **credentialType** | Managed/workload identity, certificate, secret, or API key by system. |
| **credentialExpiry/rotation** | Manages secret exposure risk and validity window. |
| **reviewAt / decommissionAt** | Prevents principals from lingering indefinitely after workload retirement. |

### 13.2. Example: report sync job

A job only needs to read aggregated transaction data and write reports to designated storage. Reasonable permissions:

~~~text
Source database:
    SELECT on approved reporting views
    no CREATE USER, DROP TABLE, or UPDATE on source data

Target storage:
    WRITE under prefix /exports/finance-report/
    no WRITE/DELETE across the whole bucket

Secret/configuration:
    READ only the job's own secret if truly needed
    no permission to list all tenant secrets
~~~

This is a conceptual permission description; exact SQL, IAM policy, and storage prefix syntax depend on the product. Check **effective permissions**, not just a role named `readonly`.

### 13.3. Prefer short-lived credentials

Where platforms support it, use **workload identity federation/managed identity**, short-lived tokens, or managed-lifecycle certificates instead of shared passwords or keys embedded in source code. Least privilege must apply **both to credentials and to the API permissions those credentials can exercise**.

Short-lived credentials **do not automatically guarantee narrow permissions** if the token holds an admin scope; likewise, narrow API permissions cannot compensate for a shared secret exposed across multiple environments.

### 13.4. When an Employee owner leaves the organization

When the engineer who owns a pipeline leaves, still-valid workloads do not necessarily have to be deleted. **Transfer ownership, rotate credentials if shared, check personal PATs, and review permissions**, then verify the workload still operates with the right permissions. Do not keep a departed person's account alive just to keep a job running.

## 14. Least privilege across cloud, containers, APIs, and data

Modern platforms have multiple policy layers: cloud IAM, Kubernetes RBAC, database grants, object storage ACLs, API scopes, and network controls. Apply least privilege **at every layer**, avoiding full-admin roles that are hard to analyze.

### 14.1. Cloud IAM

- Use roles/policies scoped to **exact actions and resource ARNs/IDs** as supported by the platform.
- Restrict environment, tenant, project/subscription/account, avoiding org-wide permissions unless necessary.
- Distinguish **resource-operation permissions** from **role-assignment or credential-creation permissions**; permission to grant permissions can create privilege escalation paths.
- Track **effective permissions**, including inherited rights, multi-level policies, and exceptions.
- Do not treat a `read-only` configuration as safe if it permits exporting all sensitive data.

### 14.2. Kubernetes and service accounts

In Kubernetes, **Role/ClusterRole and RoleBinding/ClusterRoleBinding** grant API permissions to users or ServiceAccounts.

| Scenario | Narrower permission |
| --- | --- |
| Job reads a ConfigMap in one namespace. | Role with `get` only on the needed ConfigMap in that namespace. |
| CI/CD deploys a workload. | Permissions to update only required deployment resources, not `cluster-admin`. |
| Monitoring reads appropriate metrics. | Read-only on approved APIs/resources. |
| ServiceAccount in a pod. | Do not auto-mount tokens/secrets or bind broad cluster roles unnecessarily. |

**Namespace scoping** and `get/list/watch` permissions must be evaluated separately: having `list` on all secrets in a namespace is far stronger than reading a single ConfigMap.

### 14.3. API scopes and OAuth

An API access token must be validated by the resource server for **issuer, audience, scope/role, expiration, and policy constraints**. A scope like `orders.read` is narrower than `orders.*`, yet the API still needs to verify **which tenant/customer owns the order**.

**Do not use OIDC ID tokens instead of access tokens** to authorize API calls. An ID token proves authentication to the RP, not authorization across arbitrary resource servers.

### 14.4. Databases and object storage

For databases, avoid letting applications use a **database superuser** just to read/write a few tables. Grant permissions by schema, view, stored procedure, or row-level controls if supported. For storage, limit **bucket/prefix/object, read/write/delete operations, and access duration** to match need.

An API with `SELECT` on the whole customer table that only displays one record in the UI can still leak data in bulk via an application bug. Least privilege at the database/API layer reduces impact if another layer is compromised.

## 15. Least privilege in SSO, SCIM, and RBAC/ABAC

**Permission synchronization** across systems commonly hits three gaps:

1. **Identity authoritative state:** what HRIS/IGA says the person is currently doing and approved for.
2. **Provisioned state:** what IdP/directory/SCIM has updated on User/Group/roles.
3. **Effective access:** what the API/application actually accepts, including local grants and sessions.

~~~mermaid
flowchart LR
    HRIS["HRIS / JML<br/>Source of truth"] --> IGA["IGA / policy<br/>Expected roles + approvals"]
    IGA --> IDP["IdP / Directory<br/>Groups + SSO claims"]
    IGA --> SCIM["SCIM / API<br/>Provisioning"]
    IDP --> APP["Application / API"]
    SCIM --> APP
    APP --> PEP["PEP / Authorization<br/>Effective access"]
    IGA --> REC["Reconciliation"]
    IDP --> REC
    SCIM --> REC
    PEP --> REC
    REC -->|"Drift / stale role / residual access"| IGA
~~~

### 15.1. Distinctions to remember

| Mechanism | What it does well | What it does not solve alone |
| --- | --- | --- |
| **IdP/SSO** | Centralized auth, MFA, federated login assertions. | Local/app permissions, old sessions, data outside IdP scope. |
| **SAML/OIDC claims** | Carries attributes asserted by the issuer. | Role freshness after Mover or data scope in APIs. |
| **SCIM User/Group** | Provisions/disables accounts and updates groups per provider. | Every vendor permission model or automatic token/PAT revocation. |
| **RBAC** | Bundles permissions by role. | Enforcing resource scope, time, and conditions without extra design. |
| **ABAC** | Checks permissions by attributes/context. | Accurate, fresh attributes if sources/PIPs are wrong. |
| **PAM/JIT** | Bounds special privileges by time/session. | Replacing full inventory, role reviews, or Leaver. |

**Do not open a local password-only login path to "fix SSO issues"** unless an approved, protected, and fully monitored fallback design exists. Such paths can create entitlements outside IAM control.

## 16. Direct permissions, inherited permissions, and out-of-catalog permissions

To assess least privilege, compute **effective access**, not just direct assignments.

| Permission source | Example | Risk |
| --- | --- | --- |
| **Direct app assignment** | User assigned an admin role directly in SaaS. | IAM removes group, yet local role stays active. |
| **Directory group** | User belongs to `finance-readers`. | Inherited roles or nested groups expand access unexpectedly. |
| **Dynamic group** | Rule `department=FINANCE`. | Wrong/stale attributes produce wrong memberships. |
| **Role hierarchy** | Admin inherits Editor and Reader. | Reviews looking only at direct role names miss inherited rights. |
| **Delegated access** | User delegated read access on another's behalf. | Delegation is not revoked during Mover/Leaver. |
| **Token/PAT/API key** | Unexpired access token after account disablement. | API keeps allowing access without checking current state. |
| **Backup/restore or manual edit** | Old User/Group restored or edited outside IGA. | Previously revoked permissions reappear. |

### 16.1. Do not use email as the permission key

Email, username, and distinguished name (DN) can change or be reused. Bind permissions to **subject ID, engagement ID, provider account ID, and resource scope** in the right namespace.

Especially with rehires, a returning person may have the same email yet **must not automatically inherit entitlements/approvals from a prior engagement**.

## 17. Temporary permissions and time controls

A project permission may need to stay active for two weeks; there is no reason to keep it for a year after the project closes.

### 17.1. Sample temporary assignment

~~~yaml
# Illustrative internal data, not a standard SCIM/RBAC schema.
assignmentId: project-read-access-910
subjectId: person-1042
engagementId: EMP-5812
roleId: project-document-reader
scope:
  tenantId: tenant-a
  projectId: project-88
effectiveAt: "2026-12-01T08:00:00+07:00"
expiresAt: "2026-12-15T18:00:00+07:00"
approvalRef: APR-992
revokeOn:
  - EXPIRES
  - MOVER_INELIGIBLE
  - LEAVER
  - SECURITY_INCIDENT
~~~

Timestamps are illustrative only. Standardize timezone, start/end boundaries, and timestamp semantics. **Do not use `createdAt` in place of `effectiveAt`.**

### 17.2. Renewal is a new decision

When an extension is needed:

- Verify the task is still valid.
- Check role owner, scope, SoD, and approvals.
- Record new timestamps and justification.
- Ensure assignments do not extend indefinitely due to a failing automated job.
- Verify permissions are revoked once justification ends.

## 18. Risk-based access requests and approvals

Not every permission needs the same number of approval steps. A common internal document-reading role may be granted via baseline policy. Exporting sensitive data or modifying IAM configuration may require multi-party approval.

### 18.1. Questions before approving

1. Who is the requester, and do they hold an active engagement?
2. What is the specific task, and can it be done with a narrower role?
3. Which owner and classification apply to the data/resource?
4. Does the scope exceed the needed tenant, department, or project?
5. How long will the permission be used? Can JIT be used?
6. Is there an SoD conflict or ability to re-grant privileges?
7. Does an existing access path already suffice, though the user is unaware?
8. Who has approval authority, and is self-approval prevented?
9. How will provisioning and revocation at end-of-need be verified?

### 18.2. Do not grant admin just to close a ticket faster

If a user gets HTTP 403 on a feature, triage:

- Did SSO/IdP authenticate successfully?
- Does the local account exist and map to the right principal?
- Which role/permission is actually required?
- Is RBAC/ABAC denying per policy, or did provisioning fail?
- Is a scope, group, or stale attribute missing?

**Granting admin "to test" is the wrong reaction** without identifying root cause and getting proper approval. Permission fixes belong at the **right layer**, without breaking least privilege.

## 19. Access review and recertification

Permissions that were once valid can become excessive after organizational changes. **Access reviews** help detect and recertify ongoing need.

### 19.1. Data reviewers need to see

| Data | Why needed |
| --- | --- |
| Subject, engagement, manager, and JML state | Know whether the person is still active and in the right role. |
| Role/permission, resource scope | Understand exact privileges rather than guessing from a group name. |
| Role owner, data owner, and `approvalRef` | Identify decision authority. |
| Assignment source, `effectiveAt`, `expiresAt` | Know whether access comes from baseline, project, or exception. |
| Effective access, role hierarchy, and direct grants | Avoid missing out-of-IGA permissions. |
| Usage signals and relevant risk data | Support keep/reduce/revoke decisions. |
| Prior review outcomes and open exceptions | Avoid renewing unverified permissions. |

### 19.2. Review decisions

- **Keep:** still needed within current scope and duration.
- **Reduce:** retain task but narrow action/resource/tenant.
- **Replace:** swap an overly broad role for a narrower role.
- **Expire/Revoke:** no longer needed or expired.
- **Investigate:** unclear data; apply risk-appropriate interim controls and assign an owner.

**Do not use "logged in recently" as proof that a permission is still needed.** Rarely used privileges can be dangerous, while frequently used ones may stem from a broken process rather than legitimate need.

### 19.3. Role mining and actual usage

Analyzing logs and current entitlements can surface redundant roles, unused permissions, and opportunities to merge or split roles. However, **usage data does not capture every business obligation**: an incident-response duty only performed during outages may rarely appear in logs. Role changes still require owner sign-off and risk assessment.

## 20. Preventing residual access and asynchronous failures

JML systems typically interact with many applications via events and connectors. A revoke command can fail, arrive late, or be overwritten by an older event.

### 20.1. Example: Mover retry after Leaver

~~~text
10:00  Mover: add finance-reader role.
10:02  SCIM Group PATCH times out; target state unknown.
10:05  HRIS sends effective Leaver: revoke permissions.
10:08  IdP disables user.
10:10  Worker retries old Mover, attempting to add finance-reader.
~~~

If the worker does not check **current HRIS status**, it can re-provision permissions after Leaver has already completed on some targets.

Required safeguards:

1. **Event ID and source version** to prevent duplicate processing.
2. **EffectiveAt** so late events are not misapplied out of order.
3. **Re-check current authoritative state** before security-impacting grant writes.
4. **Idempotency** and target readback before retrying after a timeout.
5. **Revoke priority** for Leaver or incidents per policy.
6. **Per-application reconciliation**, not only aggregate status.
7. **Exceptions with owner/SLA** when revocation cannot yet be verified.

### 20.2. Distinguishing four states

| State | Meaning |
| --- | --- |
| **DESIRED/EXPECTED** | IAM computes what permissions the user *should* have. |
| **SENT/ACKNOWLEDGED** | Connector sent the request and got (or missed) a response. |
| **PROVISIONED** | Account/group/role was updated on the target. |
| **ACCESS_VERIFIED** | Actual permissions at the resource/API match policy. |

For sensitive permissions, report **revocation complete** only when final evidence exists within the controlled scope, or explicitly record unverified systems and compensating mitigations.

## 21. Enforcement and reconciliation architecture for Least privilege

~~~mermaid
flowchart TD
    HR["HRIS / Contract<br/>Joiner-Mover-Leaver"] --> IGA["IGA<br/>Eligibility + Approval + SoD"]
    CATALOG["Role / Permission catalog<br/>Owner + Scope + TTL"] --> IGA
    IGA --> DESIRED["Expected entitlements"]
    DESIRED --> PROV["Connector / SCIM / Directory"]
    PROV --> APP["Application IAM / local roles"]
    IDP["IdP / MFA / SSO"] --> APP
    APP --> PEP["PEP: API / Resource authorization"]
    DESIRED --> RECON["Reconciliation engine"]
    APP --> RECON
    PEP --> RECON
    RECON -->|"Drift, excess, orphan, stale"| EX["Exception + owner + mitigation"]
    EX --> IGA
    RECON --> AUD["Audit / Access review"]
~~~

Some applications lack SCIM or expose proprietary role APIs; connectors must then use vendor-supported mechanisms. **Do not assume a permission with the same name across different applications carries the same impact.**

### 21.1. Conceptual reconciliation

~~~text
reconcileLeastPrivilege(subject, target):
    currentIdentity = loadTrustedCurrentIdentityAndEngagement(subject)
    expected = calculateApprovedScopedTimeBoundEntitlements(currentIdentity)

    actual = readEffectiveTargetAssignmentsAndPermissions(target, subject)
    if actual is unknown:
        openExceptionAndApplyRiskBasedMitigation()
        return

    excess  = actual - expected
    missing = expected - actual

    for permission in excess:
        scheduleAuthorizedRevocation(permission)

    for permission in missing:
        if stillEligibleAndApproved(permission, currentIdentity):
            scheduleAuthorizedGrant(permission)

    verifyTargetStateAndSessionRisk()
    recordAuditWithOwnerAndPolicyVersion()
~~~

**Pseudocode** only expresses the principle; actual permissions can be **structured sets** involving tenant, resource, duration, role hierarchy, multiple assignment sources, and ABAC decisions. Simple set subtraction may not fit inherited rights or resource conditions. Production implementations require a reliable effective-entitlement evaluator.

### 21.2. Prioritizing revocation of excess permissions

When reconciliation finds an **excess** permission, the risk usually differs from a missing needed permission. For admin rights or sensitive resources, prioritize controlled isolation/revocation and verification; for standard rights, also consider service impact and dependent systems.

Do not blindly delete a production machine account simply because its owner changed. Reduce risk while preserving legitimate services, with a clear owner and remediation timeline.

## 22. Protecting permission data, logs, and audit evidence

To account for a decision, IAM needs to know:

- **Who** was granted or stripped of permission?
- **From which source** did the request originate?
- **Which role/permission**, under which resource scope?
- **Who approved**, under which policy/SoD rules?
- **From when until when** is it effective?
- **What did the connector do**, and what error code was returned?
- **What did the application actually permit/deny**?
- **How were exceptions and residual permissions** handled?

### 22.1. Suggested audit fields

| Field | Purpose |
| --- | --- |
| `eventId`, `traceId`, `assignmentId` | Correlates lifecycle and grant/revoke execution. |
| `subjectId`, `engagementId`, `accountId` | Avoids confusing people and accounts. |
| `roleId`, `permissionId`, `scope` | Captures the actual governed permission. |
| `assignmentSource`, `approvalRef` | Proves justification for the grant. |
| `policyId`, `policyVersion`, `sodCheck` | Identifies rules applied. |
| `effectiveAt`, `expiresAt`, `verifiedAt` | Tracks validity, expiration, and verification. |
| `targetSystem`, `targetAccountId` | Identifies the exact target. |
| `requestedAction`, `providerResult` | Records grant/revoke/failed/unknown. |
| `effectiveAccessResult` | Shows how permissions at the resource were verified. |
| `exceptionId`, `ownerTeam`, `dueAt` | Tracks open drift exceptions. |

Example:

~~~json
{
  "eventType": "ENTITLEMENT_REVOKED_VERIFIED",
  "traceId": "mover-person-1042-20261201",
  "subjectId": "person-1042",
  "engagementId": "EMP-5812",
  "roleId": "sales-editor",
  "scope": "tenant-a/sales",
  "assignmentSource": "BUSINESS_ROLE_POLICY",
  "policyVersion": "rbac-access-v7",
  "targetSystem": "customer-saas",
  "targetAccountId": "user-8802",
  "requestedAction": "REVOKE",
  "providerResult": "SUCCESS",
  "effectiveAccessResult": "DENIED_VERIFIED",
  "verifiedAt": "2026-12-01T01:10:00Z"
}
~~~

Illustrative log **is not a mandatory standard schema**. Do not log passwords, OTPs, access/refresh tokens, cookies, client secrets, private keys, or excessive HR data. Restrict read access, encrypt, protect integrity, and enforce appropriate retention.

### 22.2. Separating permissions from usage activity

An access log shows what a user **actually accessed**, while an entitlement inventory shows what they **could access**. IAM teams must use **both** when assessing excess permissions: absence of usage logs does not prove a permission does not exist, and an existing permission does not prove abuse occurred.

## 23. Case study: department transfer leaving an old role in one app

**Context:** Mai is a Sales representative assigned `customer-exporter` to export customer data within an approved scope. On Dec 01, Mai transfers to Finance and only needs `finance-report-reader`. HRIS updates properly; IdP groups change, yet one SaaS application retains the old direct role.

| Fictional timestamp | Event | State to observe |
| --- | --- | --- |
| **Nov 30 16:00** | HRIS announces Mover effective Dec 01 08:00. | Person/Engagement and source version are accurate. |
| **Dec 01 08:00** | IAM computes new expected roles. | Finance Reader needs approval; Customer Exporter must be revoked. |
| **Dec 01 08:01** | Directory/IdP removes Sales group. | New IdP group is right, but does not prove SaaS access is gone. |
| **Dec 01 08:03** | SCIM adds Finance group successfully. | Drift may still exist on the direct role. |
| **Dec 01 08:05** | Reconciliation finds SaaS still holds direct role `customer-exporter`. | Over-privileged access; alert raised. |
| **Dec 01 08:06** | Security/owner assesses risk of active old sessions. | Restrict export and handle sessions per policy. |
| **Dec 01 08:10** | IAM/app owner revokes direct role. | Must read back local entitlements. |
| **Dec 01 08:12** | Authorized test confirms Mai can no longer export Sales data. | API DENIED evidence captured; Finance access works properly. |

### 23.1. Analysis

1. Checking only **SSO and group claims** misses directly assigned local roles.
2. Mover workflows must handle both **new grants** and **old revocations**, not prioritize only one direction.
3. The `customer-exporter` role is especially sensitive due to bulk data export capability; it needs clear scope, grant history, and duration.
4. An application accepting login does not prove permissions are right.
5. Mark complete only when **target resources enforce expected permissions**, or a governed, mitigated exception exists.

### 23.2. What if Mai leaves the next day?

Upon Leaver, the system must cancel the new Finance access and any remaining Sales permissions, handle local accounts, API keys, tokens/sessions, and related delegations. A retry of the previous day's Mover **must not re-grant permissions** after Leaver takes effect.

## 24. Common mistakes when applying Least privilege

| Mistake | Why it creates risk | How to improve |
| --- | --- | --- |
| **Giving everyone admin to reduce tickets** | Amplifies blast radius upon compromise or error. | Task-based roles, request/JIT workflows. |
| **Role named `read-only` with org-wide scope** | Exposes data beyond job scope. | Scope by tenant/project/unit. |
| **Birthright granting many sensitive apps** | Permissions granted before actual need. | Shrink baseline, enforce owners and reviews. |
| **Only adding roles during Mover** | Privilege creep. | Compute expected state and revoke delta. |
| **Disabling only IdP during Leaver** | Local passwords and sessions/PATs stay active. | Multi-target deprovisioning and API verification. |
| **Trusting roles in tokens indefinitely** | Stale claims after revocation. | Appropriate TTLs, invalidation, and current policy checks. |
| **Ignoring role hierarchy/nested groups** | Inherited access exceeds direct role. | Compute effective access. |
| **Running apps as database superuser** | Compromised app can modify/drop entire DB. | Dedicated per-job/schema/view privileges. |
| **Service accounts without owners** | Residual machine secrets and entitlements. | Inventory, owner, rotation, and decommission. |
| **Wildcard API token scopes** | Every endpoint accepts the same credential. | Split scopes by API/action/resource. |
| **No expiration on project access** | Temporary access becomes permanent. | TTL/recertification and auto-revocation. |
| **Relying only on SCIM HTTP success** | Local roles/sessions may remain unchanged. | Readback and verify enforcement at API. |
| **Granting based on matching email** | Rehire/reused email grants access to wrong person. | Stable subject/engagement mapping. |
| **Disabling authorization to fix 403** | Bypasses controls that are working as intended. | Investigate role source, policy, and provisioning. |

## 25. Metrics for evaluating Least privilege

| Metric | Suggested measurement | Governance question |
| --- | --- | --- |
| **Rate of permissions with clear owner and scope** | Fully governed roles/permissions ÷ total in scope. | Who is accountable and what does the permission cover? |
| **Rate of assignments with valid justification** | Active roles with valid source/approval/eligibility ÷ total checked assignments. | Are there out-of-process grants? |
| **Verified excess permissions** | Number of entitlements exceeding expected per reconciliation. | How severe is privilege creep? |
| **Standing privileged access rate** | Privileged assignments without time/context bounds ÷ total privileged roles. | Can these move to JIT? |
| **Joiner provisioning latency** | From `activationAt` until valid permissions are verified. | Do new hires get needed access on time? |
| **Mover revocation latency** | From `effectiveAt` until old roles lose effect. | How long do old department rights linger? |
| **Leaver revocation latency** | From termination time until in-scope access is verified blocked. | How wide is the residual access window? |
| **On-time temporary permission expiration rate** | Assignments reaching `expiresAt` revoked and verified ÷ total due. | Is temporary access becoming permanent? |
| **Open SoD violations** | Existing conflicting permission combinations. | Are there fraud or self-approval paths? |
| **Access review completion rate** | Due permissions certified or revoked on time ÷ total due for review. | Is recertification meaningful? |
| **Service principal owner coverage** | Workload identities with valid owner/scope/review ÷ total workloads. | Are there orphaned machine accounts? |
| **Reconciled entitlement rate** | Systems/assignments with expected-vs-actual verification ÷ total managed. | Are we measuring actual permissions? |
| **Overdue revocation exceptions** | Unverified revocations with owner/deadline past SLA. | Is unaddressed residual access lingering? |

Every metric must state **application scope, tenant, account type, denominator, period, and observability**. Do not report "100% of permissions revoked" if uninventoried apps exist or there is no way to verify sessions/PATs.

## 26. Self-assessment checklist

1. Is **least privilege** defined across subject, action, resource, scope, time, and conditions?
2. Are **authentication/SSO** and **authorization/effective access** clearly separated?
3. Does every role have an **owner, permission set, scope, version, eligibility, and review cycle**?
4. Do birthright roles truly contain only permissions needed by eligible groups?
5. Are **business roles, technical roles, direct roles, and group-based assignments** distinguished?
6. Are role hierarchy, nested groups, local grants, and delegated access accounted for when computing effective access?
7. Are **RBAC combined with ABAC** used to constrain tenant, data, action, and context instead of global roles?
8. Are **SoD** and delegation/credential-creation privileges checked before approving sensitive roles?
9. Do administrative privileges use **JIT/PAM, step-up MFA, time-bound scope, and usage monitoring** where appropriate?
10. Do project/exception permissions have **`effectiveAt`, `expiresAt`, approved renewal, and auto-revoke**?
11. Does **Joiner** verify the person and Start date before enabling rights, separating preboarding from production?
12. Does **Mover** compute both **new grants and revocations**, rather than only changing IdP groups?
13. Does **Leaver** lock IdP and revoke local permissions, groups, roles, sessions/tokens/PATs, and API keys in scope?
14. Are rehires evaluated under a **new engagement**, without automatically restoring old entitlements?
15. Do service/workload accounts have **dedicated principals, owners, credential lifecycles, and minimal API scopes**?
16. Are cloud, Kubernetes, database, storage, and API permissions bounded by action/resource/namespace and environment?
17. Are **SCIM User/Group success** and **actual app role/session revocation** kept distinct?
18. Are **source event version, `effectiveAt`, idempotency, and stale retries after Leaver** checked to prevent re-provisioning?
19. Are all secondary accounts, out-of-catalog roles, local passwords, and direct grants inventoried?
20. Do access reviews display **effective permissions, scope, owner, grant source, expiry, and SoD**?
21. Can audits trace from **HRIS event/approval → policy → assignment → connector → target outcome** without logging credentials?
22. Are **privilege creep, JML revoke latency, permanent admins, access-review coverage, and residual access** measured?
23. Do support processes avoid **granting admin or disabling policies just to resolve HTTP 403 tickets**?
24. Do unrevoked/unverified exceptions have an **owner, deadline, mitigation, and closure evidence**?

**Key takeaway:** **Least privilege means granting enough permissions for legitimate duties, and no broader, no more, and no longer than necessary.** To achieve this, IAM must design **clear roles/permissions/scopes**, enforce **RBAC/ABAC and SoD**, apply **JIT/PAM** for special privileges, synchronize changes across **IdP, directory, SCIM, and applications**, and **read back actual permissions**. Throughout the **Joiner–Mover–Leaver** lifecycle, focus not only on granting new permissions, but also on **revoking permissions whose justification has ended**, handling sessions/tokens/machine accounts, and preserving audit evidence to measurably and accountably reduce residual access.
