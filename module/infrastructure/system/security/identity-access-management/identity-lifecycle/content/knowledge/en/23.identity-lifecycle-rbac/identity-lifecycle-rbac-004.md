# Role Assignment in RBAC: Assigning the Right Role to the Right Person at the Right Time

An employee who recently joined Finance is granted permission to read expense reports. Six months later, they transfer to Operations and need permission to manage deployment tasks, yet must no longer view old financial data. If IAM only adds the new role without revoking the old one, **access will accumulate beyond job needs**. Conversely, if a system auto-grants permissions based solely on an unverified department name, an employee could receive sensitive access whenever HR records are updated erroneously.

**Role assignment** is the process of associating a subject or account with one or more defined **roles** in the **Role-Based Access Control (RBAC)** model. Its purpose is to turn job requirements and approval decisions into bounded access rights that can be reviewed, modified, and revoked. Role assignment must be managed as **a lifecycle-bound relationship**, not merely checking a box in an admin UI.

This lesson belongs to the **RBAC** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module's scope is identity lifecycle management under **Joiner–Mover–Leaver (JML)**: verifying users, creating accounts, granting access, reviewing, and revoking upon role changes, combining **IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing** to reduce residual access.

After this lesson, learners can:

- Distinguish **subject, account, role, permission, entitlement, session**, and role-assignment relations.
- Explain role assignment types: **birthright**, policy-driven automatic, request/approval-based, temporary, and privileged.
- Design a **role catalog**, eligibility criteria, approval policies, validity windows, and **Separation of Duties (SoD)** conflict controls.
- Describe flows from **HRIS/IGA → directory/IdP → SCIM/applications** and limitations of syncing roles via groups, claims, or APIs.
- Properly handle **adding and revoking roles** during Joiner, Mover, Leaver, rehire, leave of absence, and owner changes.
- Distinguish a **successful role-assignment command** from **verified actual access** in target applications.

## 1. What Is Role Assignment in RBAC?

In the RBAC model, users need not be granted individual permissions one by one. The organization defines **roles** representing bundles of responsibilities; each role links to appropriate permissions. Subjects are then **assigned to roles** and can exercise those roles' permissions according to system rules.

For example:

- Role **finance-reader** permits viewing approved financial reports.
- Role **expense-approver** permits approving expenses within an assigned scope.
- Role **release-operator** permits deploying a specific group of applications under operational procedures.

Assigning **finance-reader** to An does not make An an administrator of the entire financial system. Granted rights depend strictly on **permission-to-role assignments** and enforcement mechanisms at the application.

### 1.1. Entities That Must Be Distinguished

| Entity | Question to Answer | Example |
| --- | --- | --- |
| **Subject / identity** | Which person or workload is being governed? | person-1042, svc-reporting. |
| **Engagement** | What employment/contract relationship does the subject have? | EMP-5812, CONTRACT-827. |
| **Account** | What account does the subject hold at the IdP or application? | idp-account-721, expense-user-882. |
| **Role** | What standardized set of responsibilities/permissions is defined? | finance-reader. |
| **Permission** | Which action on which resource is permitted? | read:finance-report. |
| **User-role assignment** | Who belongs to which role, and on what basis? | An → finance-reader. |
| **Permission-role assignment** | Which actions is a role allowed to perform? | finance-reader → read:finance-report. |
| **Session / activation** | Which roles are activated in a session, if supported by the system? | Admin session activates only operator-role. |
| **Entitlement** | Concrete rights represented and enforced by the target system. | Group membership, app role, local permission. |

Applications may use terms like **role**, **group**, **profile**, **policy**, or **entitlement** differently. IAM must maintain clear mapping tables rather than assuming everything is the same technical object.

### 1.2. Core Relationships

~~~mermaid
flowchart LR
    U["Subject / User"] -->|"User-Role Assignment"| R["Role"]
    R -->|"Permission-Role Assignment"| P["Permission"]
    P --> RES["Action on Resource"]
    U -->|"Initiates"| S["Session"]
    S -->|"Activated role<br/>if supported"| R
    HR["HRIS / JML / Approval"] -->|"Conditions and assignment basis"| U
~~~

In basic RBAC, these relationships are commonly denoted:

~~~text
USERS       = set of managed subjects
ROLES       = set of roles
PERMISSIONS = set of resource operation rights

UA ⊆ USERS × ROLES          (user-role assignment)
PA ⊆ PERMISSIONS × ROLES    (permission-role assignment)

AssignedRoles(user) = roles directly attached to user
EffectivePermissions(user) = permissions provided by valid roles
                             per system and policy
~~~

These expressions describe logical modeling, **not a mandatory database schema or RBAC API**. Role hierarchy, session activation, SoD, temporal validity, and ABAC checks can make effective permission sets more complex.

## 2. Role Assignment Is Not Unconditional Access

The condition **"user has role"** is not enough to conclude all of the user's actions are allowed.

The system may also check:

1. **Identity status**: does the subject still have a valid working relationship?
2. **Account status**: is the user provisioned, enabled, and unlocked?
3. **Validity window**: has the assignment started, not expired, and not been revoked?
4. **Session**: if the system requires role activation, is the role active in the session?
5. **Scope**: which project, tenant, customer account, or environment does the role apply to?
6. **SoD and policy**: are there conflicts with other roles or special access conditions?
7. **Current data**: does the requested resource fall within the user's permitted scope?
8. **Target system state**: has the entitlement actually synced and been enforced?

For instance, **expense-approver** may only approve expenses for Unit A within a certain timeframe. If an app only understands global roles without checking unit scope, IAM needs **scoped roles**, dedicated mappings, or **ABAC** controls in the application; you cannot assign a broad role and expect the role name to limit data by itself.

## 3. Common Types of Role Assignment

| Assignment Type | Activation Source | Characteristics | Risk If Poorly Designed |
| --- | --- | --- | --- |
| **Birthright / baseline** | Valid engagement and standard attributes. | Shared minimum access, often automated by policy. | Granted before Start date or overly broad for all employees. |
| **Business-role assignment** | Job code, team, duty, or business need. | Matches job function, has conditions and owner. | Old mappings keep access on Mover. |
| **Request-based** | User/manager requests access. | Requires approval, reason, duration, and SoD check. | Self-approval or roles with no expiration. |
| **Temporary assignment** | Project, staff coverage, incident handling. | Clear start/end or TTL, auto-expires. | Temporary access lingers permanently. |
| **Privileged/JIT assignment** | Verified and permitted admin task. | High privilege, often requires step-up, session, monitoring. | Standing admin, strong credentials without SoD checks. |
| **Emergency / break-glass** | Incident needing rapid action per emergency process. | Special approval/monitoring and post-incident review. | Abuse of exceptions, failing to revoke after incident. |
| **Service/workload role** | System or application requiring machine access. | Bound to technical principal, workload, and ops owner. | Orphan machine accounts or overly broad human roles. |

**Automatic role assignment does not mean skipping approval.** Baseline permissions may be approved at the **policy and role catalog** level, while sensitive privileges require per-request approval.

### 3.1. Direct Assignment and Group-Based Assignment

**Direct assignment**: the application or IAM assigns a role directly to an account. **Group-based assignment**: the user is added to a group, and the target system maps that group to a role.

~~~text
Direct:
  subject → application role → permission

Group-based:
  subject → directory/IdP group → SCIM Group or SSO claim
          → application role mapping → permission
~~~

Both paths require control. If IAM revokes only the group while the user keeps a **directly assigned local role**, access can persist. Conversely, if an app relies on **nested groups** or dynamic groups, direct membership may not reflect total effective access.

## 4. Role Catalog: Prerequisite for Proper Assignment

A role catalog is a governed inventory describing the purpose, permissions, owner, and assignment conditions of each role. When a catalog is vague, approval easily degrades into "picking a role whose name sounds right."

### 4.1. Recommended Metadata

| Catalog Field | Governance Question |
| --- | --- |
| **roleId / name** | Which role, which stable ID, and which namespace? |
| **description / purpose** | What is the exact business or technical responsibility? |
| **roleType** | Baseline, business, application, privileged, or workload? |
| **application / environment** | Which app, tenant, project, or environment does it cover? |
| **permissionSet / scope** | Exactly which permissions and limits does it grant? |
| **roleOwner** | Who is accountable for the role's meaning and permissions? |
| **eligibilityPolicy** | Who may be assigned it, based on which attribute source? |
| **approvalPolicy** | Who approves; must a data owner or security approve? |
| **sodConstraints** | Which roles conflict, and what extra conditions apply? |
| **assignmentDuration** | Default/maximum duration; is recertification required? |
| **reviewFrequency** | How often are the catalog and assignments reviewed? |
| **provisioningMapping** | Deployed via SCIM Group, app API, directory group, or other mapping? |
| **version / state** | Role version; ACTIVE, DEPRECATED, or RETIRED. |

### 4.2. YAML Catalog Example

~~~yaml
# Internal policy illustration, not a standard RBAC/SCIM schema.
roleId: finance-report-reader
displayName: Finance report reader
roleType: BUSINESS
applicationId: finance-portal
environment: production
permissions:
  - report.read
resourceScope: approved-finance-department
ownerTeam: finance-data-governance
eligibility:
  workerTypes: [EMPLOYEE]
  departmentIds: [FINANCE]
approval:
  required: true
  approvers: [manager, data-owner]
constraints:
  forbiddenConcurrentRoles: [finance-payment-issuer]
assignment:
  maxDurationDays: 180
  reviewRequired: true
state: ACTIVE
version: 4
~~~

**The 180-day limit and rules above are illustrative only.** Every organization must define durations, scopes, and approvals according to actual risk, regulations, and policy. Having a `roleId` matching a group name does not mean that group automatically exists or functions as a role in every provider.

### 4.3. Permission-Role Assignments Require Separate Review

IAM teams must track not only **who holds a role** but also **what permissions that role contains**. If an owner adds full data-export permission to **finance-reader**, every user holding that role receives elevated access without submitting a new request.

Consequently, modifying a role's permissions requires **change control, impact assessment, SoD checks, testing, and versioning**, along with notifying or re-reviewing active assignments when significant changes occur.

## 5. Authoritative Sources and Subject Correlation

In the IAM lifecycle, roles should not be assigned just because an email or display name matches an approved person. Link accurately:

~~~text
HRIS / contract system
       ↓  person ID + engagement ID + effective date
IAM / IGA
       ↓  stable subject ID + identity proofing
Directory / IdP account
       ↓  account ID and status
Application account / SCIM User
       ↓  application-specific user ID
Role assignment / entitlement in application
~~~

| Identifier | Purpose | Note |
| --- | --- | --- |
| **personId** | Reference to a human from a verified source. | Not identical to email. |
| **engagementId** | Specific employment/contract period. | Supports Leaver, rehire, and engagement transitions. |
| **subjectId** | Consistent subject identifier in IAM. | Tied to issuer/namespace scope. |
| **directoryObjectId** | Directory account identifier. | DN, UPN, or username may change. |
| **OIDC issuer + sub** | Authenticated subject in an OIDC domain. | Do not assume `sub` is globally unique across issuers. |
| **SCIM id** | User resource ID at the service provider. | Do not arbitrarily use employeeNumber as SCIM id. |
| **applicationRoleId** | Actual role in the application. | May differ from IAM catalog role name. |

**Each assignment must bind to the exact subject and active engagement.** Upon rehire, matching the same Person must not automatically restore roles from the previous engagement.

## 6. Eligibility Rules and Role Assignment Decisions

Before granting a role, IAM must determine whether **the requester is eligible** and **the requested access is legitimate**.

Condition-oriented policy example:

~~~text
ASSIGN finance-report-reader IF
    subject.engagementState == "ACTIVE"
    AND subject.workerType == "EMPLOYEE"
    AND subject.departmentId == "FINANCE"
    AND subject.identityVerified == true
    AND role.state == "ACTIVE"
    AND request.resourceScope in approvedScopes(subject)
    AND request.hasValidApproval == true
    AND not violatesStaticSoD(subject, role)
    AND request.effectiveAt <= request.expiresAt
~~~

This is **policy pseudocode**, not an executable RBAC statement. Systems must distinguish validity of **HRIS data**, approval decisions, time bounds, and target assignment results.

### 6.1. Birthright Does Not Mean Every Employee Has the Same Access

Baseline access may depend on worker type, organization, region, or device posture. Accounts created prior to Start date are normally **not yet eligible for business permissions** unless an approved preboarding scope exists.

Example:

- Account pending activation: has an IdP entry, but lacks permission to read financial systems.
- ACTIVE employee: holds necessary baseline access per policy.
- Contractor: holds only contract-aligned roles and appropriate expiration.
- Privileged user: production access requires enhanced approval and authentication, never inferred solely from department.

### 6.2. A Manager Is Not Always the Sufficient Approver

Managers understand job needs, yet **data owners or application owners** usually understand data scope and risk. For sensitive roles, workflows may require the manager to confirm business need and the data owner to approve access, followed by IAM checking SoD and provisioning.

Never let requesters **self-approve**, and prevent a new manager from automatically granting themselves access to all subordinates' data merely due to a reporting-line change.

## 7. Separation of Duties: Preventing Conflicting Access Combinations

**Separation of Duties (SoD)** is the principle of separating duties that one person must not perform end-to-end, reducing fraud, errors, and abuse of privilege.

### 7.1. Static SoD (SSD)

**Static Separation of Duties** restricts **assigning conflicting roles simultaneously** to one subject.

Example:

- Role **vendor-create** allows creating vendors.
- Role **vendor-payment-approve** allows approving vendor payments.
- Policy forbids one person from holding both roles within the defined business scope.

If An already holds `vendor-create`, a request to assign `vendor-payment-approve` must be rejected or handled through a policy-sanctioned controlled exception, rather than merely issuing a SCIM group-add.

### 7.2. Dynamic SoD (DSD)

**Dynamic Separation of Duties** may allow one subject to **be assigned** multiple roles while **forbidding simultaneous activation or use** of conflicting roles within the defined context, when the system supports session activation or transaction controls.

For instance, an employee trained in two support functions must not both create and approve **the same transaction**. In many applications, this constraint requires **transaction-level** checks and actor history, which cannot be achieved solely through Group synchronization.

| Control | Key Question | Typical Enforcement Point |
| --- | --- | --- |
| **SSD** | Can conflicting roles be assigned simultaneously? | IAM/IGA prior to assignment. |
| **DSD** | Can they be activated/used simultaneously in a session or transaction? | Session manager, application policy, workflow engine. |
| **Data-based SoD review** | Did one person execute two conflicting steps on the same transaction? | Business app, audit, and reconciliation. |

**Not every application supports DSD under the RBAC model.** If an app only supports static groups, controls must be added in approval flows or authorization design—do not claim group membership satisfies SoD by itself.

## 8. Role Hierarchy and Inherited Permissions

An RBAC model may define a **role hierarchy**: senior roles inherit permissions of junior roles along defined relationships.

~~~mermaid
flowchart TD
    ADMIN["finance-admin"] -->|"inherits permissions"| EDIT["finance-editor"]
    EDIT -->|"inherits permissions"| READ["finance-reader"]
    READ --> P1["report.read"]
    EDIT --> P2["report.update"]
    ADMIN --> P3["role.manage"]
~~~

If `finance-admin` is assigned, permissions can include those of both `finance-editor` and `finance-reader`. IAM must inspect **effective permissions**, not just directly assigned role names.

### 8.1. Role Hierarchy Risks

- Senior roles may inherit more permissions than approvers intend.
- Changing a junior role's permissions expands access for all senior roles.
- Nested relations can introduce **indirect SoD conflicts**.
- Cycles or unvalidated hierarchy designs can corrupt permission calculation.
- Nested groups in a directory are not **strictly equivalent** to application role hierarchies.

When approving assignment of a hierarchical role, display or compute **effective permissions**, SoD impact, and data sensitivity before deciding.

## 9. Controlled Role Assignment Workflow

A role assignment workflow should have its own lifecycle rather than merely a "added to group" status.

~~~mermaid
flowchart TD
    A["HRIS event / Access request"] --> B["Resolve subject + engagement<br/>and current status"]
    B --> C["Look up role catalog, scope,<br/>eligibility + SoD"]
    C --> D{"Eligible?"}
    D -->|"No"| X["DENIED / manual review<br/>log reason"]
    D -->|"Yes"| E["Approval per policy<br/>owner / manager / security"]
    E --> F{"Approved?"}
    F -->|"No"| X
    F -->|"Yes"| G["Schedule effectiveAt<br/>expiresAt + policy version"]
    G --> H["Provision role/group<br/>via appropriate connector"]
    H --> I["Read back actual entitlements<br/>in target application"]
    I --> J{"Matches expected permissions?"}
    J -->|"No"| K["Exception + controlled retry<br/>owner + SLA"]
    K --> I
    J -->|"Yes"| L["ACTIVE_VERIFIED<br/>audit + review schedule"]
~~~

### 9.1. Core Steps

1. **Receive valid request:** authoritative JML event or access request from an authorized party.
2. **Resolve subject:** verify Person, Engagement, target account, and mapping source.
3. **Check eligibility:** ACTIVE status, engagement type, position, and work scope.
4. **Consult role catalog:** ensure role is active, with exact permissions and scope.
5. **Evaluate SoD and least privilege:** avoid overly broad or conflicting roles.
6. **Approve:** use appropriate owner/manager/data owner; record time limit and justification.
7. **Schedule validity:** compute accurate Start date, `effectiveAt`, `expiresAt`, and timezone.
8. **Provision:** push role to IdP, directory group, SCIM/API, or directly to the application.
9. **Verify:** read back User/Group/role and test resource permissions when required.
10. **Review and revoke:** upon expiration, Mover, Leaver, policy change, or detected risk.

**Do not treat an HTTP 200 or a closed ticket as proof that a role is properly active.** Inspect response semantics and verified target state.

## 10. Assignments with Effective Times and Expirations

A role assignment does not always last indefinitely. Multiple timestamps exist:

| Timestamp | Meaning |
| --- | --- |
| **requestedAt** | When the request was created. |
| **approvedAt** | When all required approvals finished. |
| **effectiveAt** | When policy permits the role to take effect. |
| **provisionedAt** | When the target system recorded the update. |
| **verifiedAt** | When actual permissions were confirmed accurate. |
| **expiresAt** | When the assignment must auto-expire or be reviewed per policy. |
| **revokedAt** | When revocation was requested or executed; field semantics must be clearly defined. |

### 10.1. Project Access Example

An employee is allowed to read project reports from December 1 through December 31 in the enterprise timezone.

- IAM stores **exact effective timestamps**, not ambiguous date strings.
- Access may be pre-staged for readiness, yet **must not be usable early** without activation controls.
- Expiry revocation jobs must also clean up direct groups/roles inside applications.
- If the user leaves on December 15, **Leaver takes precedence**; do not wait until December 31.
- If app tokens hold stale claims, determine how sessions are terminated or permissions checked in real time.

### 10.2. Temporary Roles May Need Renewal

Renewal must not be inferred simply because the user still works on the task. If policy requires, perform **re-evaluation of need, owner approval, SoD checks, and a new duration**. Renewal must be a new audited decision; never silently set `expiresAt` to infinite.

## 11. Assigning Roles Across IdP, Directory, SCIM, and Applications

A logical role in IGA usually maps to **technical objects** in each system.

| Enforcement Point | Possible Mechanism | Crucial Limitation |
| --- | --- | --- |
| **Directory/LDAP/AD** | Group membership, attributes, or privilege mechanisms. | Groups do not always equal application roles; nested groups have specific semantics. |
| **IdP** | App assignment, group mapping, role claims, access policies. | SSO authentication does not mean application authorization updated. |
| **SCIM User** | Create/update accounts and select User attributes. | `roles` attribute may exist in schema, yet **permission meaning is provider-defined**. |
| **SCIM Group** | Add/remove group members if provider supports it. | Groups might not map to sensitive roles or may be managed manually. |
| **Application API** | Assign specific roles, scopes, or local entitlements. | Requires dedicated connector tokens, versioning, provider-side permission checks. |
| **PAM/Privileged platform** | Temporary admin rights, sessions, and managed credentials. | Usually requires separate step-up/approval, not standing groups. |

### 11.1. SCIM Does Not Standardize All Role Models

SCIM 2.0 (RFC 7643/7644) primarily standardizes User, Group, and HTTP operations. A User may carry a **roles** attribute in the schema, yet **application role assignment** is not uniformly standardized by SCIM: providers may support only Groups, require custom APIs, or reject writes to `roles`.

Mover flow example:

~~~text
IGA expected state:
    finance-reader = ACTIVE
    sales-editor   = REVOKED

Target A:
    mapping: SCIM Group finance-readers / sales-editors

Target B:
    mapping: application-specific Role Assignment API

Target C:
    mapping: IdP group claim + local authorization policy
~~~

Every target must be **checked for capabilities and mappings**; do not push a generic SCIM `roles` field assuming all systems grant permissions identically.

### 11.2. Group Claims in SSO Can Be Stale

When an OIDC ID token or SAML assertion carries group info, an app may create a session and cache those roles. After IAM removes the group:

- The IdP reflects the new membership, yet **old tokens** still carry the previous groups.
- Application sessions may continue using old permissions until expiration.
- An app may hold direct roles unaffected by new claims.
- An API may need online authorization checks rather than blindly trusting issued claims.

Therefore, **group sync alone does not guarantee instant revocation**. For Leaver or privileged access, plan session/token revocation and verify target access paths per product capability.

## 12. Role Assignment in Joiner

When someone new joins, access must stem from **a verified engagement** and job policy, not from early account creation.

### 12.1. Joiner Flow

1. HRIS/contract system confirms **Person, Engagement, workerType, and Start date**.
2. IAM deduplicates, creates a subject ID, and correlates accounts to the right person.
3. IGA determines **birthright roles** from approved policies.
4. Non-baseline permissions go through appropriate request/approval workflows.
5. SoD, scope, durations, and validity are checked before provisioning.
6. IdP/directory/apps are prepared as supported; pending accounts do not default to production permissions.
7. At effective time, recheck HRIS status and policy before activating.
8. Reconcile actual application permissions; open cases for missing or over-scoped access.

### 12.2. Pre-Start-Date Joiner Example

**Context:** HRIS creates a record on Nov 20 with Start date Dec 1. IGA computes baseline groups and `expense-submitter`.

| Milestone | Valid State |
| --- | --- |
| **Nov 20** | HRIS record exists; does not imply user access yet. |
| **Nov 25** | IdP account pre-provisioned, disabled/pending activation. |
| **Dec 1** | After source verification and eligibility, roles activate on time. |
| **Post-activation** | Target apps have correct accounts/roles; IAM verifies and audits. |

Do not "fix login errors" by enabling roles before Start date if the user is not yet eligible. For **preboarding**, use dedicated scope-limited roles with explicit approval.

## 13. Role Assignment in Mover: Adding New Must Accompany Revoking Old

**Mover** can involve changing department, duty, manager, project, or engagement type while the subject remains employed. The appropriate role set must be **recomputed in full** from the effective state, rather than merely appending new roles.

### 13.1. Before and After Comparison

| Item | Before Mover | After Mover |
| --- | --- | --- |
| **Department** | SALES | FINANCE |
| **Manager** | manager-S | manager-F |
| **Expected business roles** | sales-reader, quote-editor | finance-reader |
| **Roles to revoke** | None in prior state | sales-reader, quote-editor |
| **New access requiring approval** | None | finance-reader per owner/policy |
| **Sessions/tokens** | May still hold Sales claims | Must evaluate updates/residual access |

### 13.2. Two Mandatory Steps

1. **Grant delta:** which valid new roles need adding? Check eligibility, approval, SoD, and `effectiveAt`.
2. **Revoke delta:** which roles are no longer permitted? Revoke direct assignments, corresponding groups/permissions, and check caches/sessions where applicable.

A Mover workflow with **GRANT** only and no **REVOKE** is a common source of **privilege creep**.

### 13.3. Does a Manager Change Automatically Change Roles?

Not necessarily. A manager change may shift approval routing for access requests or ABAC policies, yet **does not automatically make the new manager owner of all resources** or grant privileged roles.

Verify:

- Does the new manager have a trusted ID and active relationship?
- Must pending access requests be rerouted to the new approver?
- Did the former manager hold viewing/approving roles requiring revocation?
- Are the employee's assignments still eligible after Mover?
- Must any prior temporary roles expire earlier?

## 14. Role Assignment in Leaver and Suspension

When an authoritative source signals **Leaver**, role revocation must be coordinated with account and credential deprovisioning.

### 14.1. Revocation Layers

| Layer | Operation | What to Verify |
| --- | --- | --- |
| **IAM/IGA** | Mark engagement ended; compute empty expected roles or minimal archival rights per policy. | No stale event re-grants roles. |
| **Directory/IdP** | Revoke groups/app assignments, lock login or account per policy. | Current account and memberships are accurate. |
| **Target SCIM/API** | Disable User, remove Group memberships/roles or local entitlements. | Read back SaaS state. |
| **Application** | Remove direct access, delegated access, project rights, and privileges. | Actual authorization denies old access. |
| **Session/token** | Revoke/limit sessions and tokens per product capability. | No unintended access paths remain accepted. |
| **Service/workload** | Transfer owners and review secrets/access tied to the leaver. | No orphan owners or user-usable credentials remain. |

**Disabling an account does not automatically delete every local role, session, or API key.** Conversely, keeping audit records does not require keeping assignments `ACTIVE`.

### 14.2. Leave of Absence, Suspension, and Return

Someone **ON_LEAVE** or **SUSPENDED** is not identical to **TERMINATED**. Policy may require suspending sensitive roles, locking sessions, or narrowing app access while preserving select metadata for verified restoration.

Upon return, IAM must:

1. Check HRIS source and effective status.
2. Re-evaluate role eligibility, approvals, SoD, and the current role catalog.
3. Avoid blindly reopening all prior access simply upon seeing ACTIVE status.
4. Re-provision only roles that remain valid; reconcile applications.

### 14.3. Rehire

When a former worker is rehired, the same **Person** may be linked if verified, yet a **new Engagement** must be created and evaluated. Do not automatically restore revoked permissions or credentials from a previous period just because the email matches.

## 15. Privileged Accounts and Just-in-Time Role Assignment

Some rights carry too much risk for standing assignment, such as:

- Modifying organization-wide IAM policies.
- Administering production databases.
- Granting access to others.
- Managing secrets or signing keys.
- Bypassing business approval workflows.

**Privileged Access Management (PAM)** or **Just-in-Time (JIT) access** mechanisms can grant access briefly, for a specific purpose, with extra verification and logging.

### 15.1. Reference JIT Flow

1. Subject is strongly authenticated and holds a valid engagement.
2. User states **task, system, scope, and duration**.
3. IAM/PAM checks eligibility, SoD, limits, and risk signals.
4. Owner or policy approves.
5. Require phishing-resistant step-up/MFA when appropriate.
6. Activate bounded privileged role or session.
7. Audit activity, permissions used, and sensitive actions per policy.
8. Upon expiry, Leaver, or incident, revoke role/session/credentials and **verify at target**.

### 15.2. Exception Risks

**Break-glass** must not become an unapproved shortcut for routine work. Emergency exceptions require owners, justification, usage controls, post-event tracking, and mandatory revocation.

A JIT role may be active for a single session only and need not be represented as a permanent Group in SCIM. Understand the exact enforcement model of the PAM/target system.

## 16. Service Account and Workload Role Assignment

**Role assignment for machines** differs from role assignment for Employees. A service principal may need permission to read an API for a scheduled job without having an HR manager or employment Start date.

| Component | How to Manage |
| --- | --- |
| **Technical principal** | Service account/workload ID accepted by provider. |
| **Owner team** | Team accountable for purpose, access, credentials, and operations. |
| **Workload identity** | Proves the specific job/service is allowed to use the principal. |
| **Role/scope** | Minimum permissions for resource and environment. |
| **Credential lifecycle** | Prefer short-lived tokens/managed identities where supported; rotate/revoke secrets. |
| **Review/decommission** | Periodic review and revocation when the workload retires. |

For instance, a reporting job only needs **report-read-only**. Never grant **tenant-admin** because it is faster to configure. When the engineer who created the job leaves, **transfer ownership and review permissions** instead of keeping a personal PAT or immediately deleting a running service account.

### 16.1. Preventing Wrong Identity-Type Binding

An application role defined for human users may not fit a service principal. Check whether the API supports **app-only authorization**, machine application roles, or specific scopes; do not assume user OIDC ID token role claims can be reused for OAuth client credentials tokens.

## 17. Executing Role Grants and Revocations Safely Under Sync Failures

In distributed systems, requests can partially succeed or be retried. Each role assignment should be tracked with its **own source and state**.

### 17.1. Suggested States

| State | Meaning |
| --- | --- |
| **REQUESTED** | Request or triggering event received. |
| **ELIGIBILITY_CHECKED** | Subject, engagement, role, and policy verified. |
| **APPROVED** | Sufficient approvals obtained per rules. |
| **SCHEDULED** | Waiting for `effectiveAt` or activation condition. |
| **PROVISIONING** | Sending changes to the target system. |
| **ACTIVE_VERIFIED** | Read back/checked and confirmed entitlements match. |
| **REVOKE_REQUIRED** | Role must be revoked due to expiry, Mover, Leaver, or policy. |
| **REVOKING** | Revocation command sent, awaiting final verification. |
| **REVOKED_VERIFIED** | Target verified to no longer retain the access. |
| **FAILED / UNKNOWN** | Operation failed or outcome unclear. |
| **EXCEPTION_TRACKED** | Has owner, SLA, and mitigation while unsynced. |

These states are a **suggested IGA design**, not a mandatory state machine in RBAC or SCIM standards.

### 17.2. Handling Retries and Event Ordering

Suppose:

~~~text
10:00  IAM receives Mover: assign finance-reader
10:02  SCIM PATCH Group times out (unclear whether applied)
10:05  IAM receives immediate Leaver: revoke all permissions
10:10  Old Mover retry job executes again
~~~

If the 10:10 retry job does not inspect the current source, it could **re-add finance-reader after Leaver**. Therefore:

- Use **event ID**, source version, and `effectiveAt` to guard against duplicates/late arrival.
- Recheck authoritative state before security-impacting grant commands.
- After timeouts, **read back target state** before retrying, especially for resource-creating requests.
- On ETag/version conflicts, fetch fresh data and recompute delta instead of blindly overwriting.
- Maintain **per-target status**; do not close the entire workflow if one SaaS app fails.
- Prioritize Leaver/incident revokes over older grants when policy requires.

## 18. Pseudocode Orchestrating Role Assignment Under JML

~~~text
onTrustedLifecycleEvent(event):
    verifySourceAuthenticityAndSchema(event)
    if alreadyProcessed(event.eventId):
        return

    subject = resolveSubjectAndEngagement(event)
    if subject is ambiguous:
        openIdentityReview(event)
        return

    current = loadLatestAuthoritativeEffectiveState(subject)
    if eventIsStaleOrSuperseded(event, current):
        recordIgnoredStaleEvent(event)
        return

    expectedRoles = evaluateRolesFromCatalogAndPolicies(current)
    expectedRoles = enforceEligibilitySoDAndApprovals(expectedRoles)
    actualAssignments = readCurrentAssignmentsAcrossTargets(subject)

    toGrant  = expectedRoles - actualAssignments
    toRevoke = actualAssignments - expectedRoles

    for assignment in toRevoke:
        enqueueRevocationWithPriority(assignment, event)
    for assignment in toGrant:
        enqueueProvisionIfStillAuthorized(assignment, event)

    verifyActualEntitlementsAndOpenExceptions(subject, expectedRoles)

onAssignmentJob(job):
    currentState = reloadAuthoritativeState(job.subjectId)
    if not stillAllowed(job, currentState):
        cancelOrRecalculate(job)
        return
    result = callTargetProviderWithMinimalDelta(job)
    recordProviderResultWithoutSecrets(result)
    actual = readBackTargetState(job)
    if actual matches expected:
        markVerified(job)
    else:
        openExceptionWithOwnerDeadlineAndMitigation(job)
~~~

**Conceptual pseudocode, not runnable code.** Real implementations must compute **role hierarchies, direct permissions, nested groups, scopes, multi-source assignments, and effective windows**. Set difference between two role sets alone cannot represent all entitlements in complex providers.

### 18.1. Distinguishing Who Owns an Assignment

A user may receive a role from **JML policy**, self-service requests, or project exceptions. When one source ends, do not remove the role if **another grant source remains valid and permitted**; conversely, do not retain a role merely because an old source was never cleaned up.

IAM must store **assignment source, approval reference, scope, and `expiresAt`** to compute expected access across valid bases. On Leaver, an ineligible principal generally must be blocked per policy regardless of how many old assignment sources remain.

## 19. Reconciliation: From Expected Roles to Actual Access

**Reconciliation** compares IAM's **expected state** with the **actual state** in IdPs, directories, SCIM/applications, and enforcement systems.

### 19.1. Discrepancy Types

| Discrepancy | Example | Action |
| --- | --- | --- |
| **Missing assignment** | IAM approved finance-reader yet app lacks role. | Check connector, mapping, approval, and controlled retry. |
| **Excess assignment** | App retains sales-editor though Mover revoked it. | Prioritize privilege reduction and verify all grant paths. |
| **Orphan role** | Role has no owner or is absent from catalog. | Isolate, evaluate, and retire/migrate per policy. |
| **Unknown principal** | App account has access yet IAM cannot identify subject. | Investigate identity mapping, local accounts, and creation source. |
| **Policy mismatch** | IAM role is right yet app maps it to broader permissions. | Fix permission-role mapping and assess impact across all users. |
| **Session drift** | Group removed yet token/session holds old role. | Revoke session or check current permissions at API as supported. |
| **Connector failure** | SCIM updates one app yet fails on another. | Per-target status and owner-tracked exception. |
| **Manual drift** | Admin assigned local role outside IGA. | Audit, verify justification, and reconcile under governance. |

### 19.2. Verification Methods

Do not inspect only IdP memberships. Verify **where permissions are actually enforced**:

1. Do the directory/IdP have accurate current user and group records?
2. Does the SCIM provider reflect matching User, Group memberships, or attributes?
3. Does the app hold any local roles, delegated permissions, or independent grants?
4. Do RBAC hierarchy and ABAC make effective access differ from direct roles?
5. Can live sessions/tokens still exercise pre-change permissions?
6. Do sensitive APIs/resources reject operations no longer allowed?

An **HTTP 200/204** response from a PATCH request is evidence only at the API layer and does not prove all steps above.

## 20. Case Study: Role Transition and Detecting Residual Access

**Context:** Mai works in Sales holding **sales-editor** with access to customer data. On Dec 1 at 08:00, Mai transfers to Finance, needing **finance-reader**. IGA plans to revoke `sales-editor` while granting `finance-reader`.

| Assumed Time | Event | What to Verify |
| --- | --- | --- |
| **Nov 30 16:00** | HRIS records Mover, effective Dec 1 08:00. | Exact person/engagement, department, and timestamp. |
| **Dec 1 08:00** | IGA computes expected roles: `finance-reader`; revoke `sales-editor`. | Policy, SoD, and non-job assignments. |
| **Dec 1 08:01** | Directory removes Sales group, adds Finance group. | Success response and replication. |
| **Dec 1 08:03** | SCIM Group Finance updates successfully. | Finance account and role in target app. |
| **Dec 1 08:04** | SCIM Group Sales returns 403 due to missing connector permissions. | Old role may stay active, creating an exception needing action. |
| **Dec 1 08:06** | Mai can still open Sales reports via an old app session. | Residual access observed; mitigate immediately per policy. |
| **Dec 1 08:12** | Owner fixes connector permissions per workflow; revoke succeeds. | Read back memberships and local entitlements. |
| **Dec 1 08:15** | App verifies `finance-reader` works and `sales-editor` has no access. | Check sessions/cache, store outcome evidence. |

### 20.1. Root-Cause Analysis

1. **HRIS and IGA can be right** while a failing SCIM request leaves target state wrong.
2. **IdP login success does not prove right permissions**; app sessions may retain Sales roles.
3. **Granting Finance access does not replace revoking Sales access**.
4. Granting Mai an admin role to "fix 403" creates inappropriate privilege.
5. Workflows may close only when states match or exceptions are approved and tracked.

### 20.2. What If Mai Leaves on Dec 2?

Leaver requires IAM to block the new Finance role, residual Sales access, and any in-scope local entitlements, sessions, tokens, or API credentials. Late-arriving Mover jobs must never keep granting roles after Leaver; **block by current authoritative state** and reconcile all target systems.

## 21. Common Role Assignment Design Mistakes

| Mistake | Consequence | Recommended Control |
| --- | --- | --- |
| **Assigning roles by name/email** | Can bind to wrong person on renames or recycled emails. | Stable subject/engagement ID and account mapping. |
| **Roles without owners** | Nobody accountable for access scope or reviews. | Role catalog with clear business/data owners. |
| **Vague role names** | Approvers do not understand real permissions. | Role descriptions, scopes, and effective permissions. |
| **Defaulting every Employee to sensitive roles** | Birthright exceeds minimum need. | Policy-based eligibility and risk classification. |
| **Only adding roles on Mover** | Privilege creep from lingering old roles. | Reconcile expected/actual and revoke delta. |
| **Missing SoD** | One person holds conflicting privileges. | SSD pre-assignment and DSD/workflow where needed. |
| **Self-approval** | Privileged roles granted without independence. | Approval chains and separation of duties. |
| **Temporary roles without expiry** | Project access lives forever. | `expiresAt`, reviews, automatic revocation. |
| **Too many bespoke roles** | Role explosion; hard to audit and maintain. | Role engineering, scope/ABAC, and versioning. |
| **Trusting all SSO group claims** | Stale claims or wrong issuers grant bad access. | Trust/claim mapping and local authorization. |
| **Relying solely on SCIM success** | App sessions, local roles, or API keys keep working. | Verify at the enforcement point. |
| **Using personal PATs for workloads** | On Leaver, must keep leaver access to keep job alive. | Dedicated workload principals, owners, and secret lifecycles. |
| **Ignoring role hierarchy** | Inherited access broader than intended. | Compute effective permissions and SoD across hierarchies. |
| **Retrying stale grants after Leaver** | Re-provisions revoked permissions. | Event versioning, authoritative recheck, and idempotency. |

## 22. Role Review and Access Recertification

**Access review** does not ask only "is the user in group X?"—it must answer **"is this role still needed for the current job, in what scope, and with what approval evidence?"**

### 22.1. Items Needing Review

- User-role assignments that are time-bound, unclear in origin, or privileged.
- Catalog roles whose permissions or owners changed.
- Permissions coming from multiple sources, nested groups, or local assignments.
- Contractors ending contracts, Employees changing departments, users on leave, or Leavers.
- Service accounts/workloads lacking owners or operating outside expected patterns.
- SoD exceptions, break-glass accounts, and overdue temporary access.

### 22.2. Review Process

1. Present reviewers with **role, permissions, scope, grant source, grant date, justified usage, and expiry**.
2. Authorized reviewers decide **keep, narrow scope, swap role, or revoke**.
3. Reviewers must not keep access based solely on usage frequency; rarely used yet highly sensitive privileges still need scrutiny.
4. Outcomes feed into IAM for execution and reconciliation.
5. Unconfirmed assignments past deadline must be handled per policy, never auto-renewed.
6. Record who decided, on what basis, and target revocation evidence.

## 23. Audit Trail of a Role Assignment

For auditing, trace from **business decision** to **enforced access**, without storing authentication secrets in logs.

### 23.1. Fields to Retain

| Field | Meaning |
| --- | --- |
| **assignmentId, eventId, traceId** | Correlate requests, events, and operations. |
| **subjectId, engagementId, accountId** | Bind the right subject and active engagement. |
| **roleId, roleVersion, scope** | Identify exact role and scope. |
| **assignmentSource** | Birthright, workflow request, Mover, temporary, or emergency. |
| **policyId, policyVersion** | Eligibility and SoD rules applied. |
| **approverIds, approvalRef** | Evidence of authorized approvers. |
| **effectiveAt, expiresAt** | Validity start and end times. |
| **targetSystem, targetAccountId** | Enforcing application/object. |
| **requestedAction, providerResult** | Grant/revoke and API outcome. |
| **verifiedAt, verificationMethod** | When and how actual state was verified. |
| **exceptionId, ownerId** | Discrepancies, accountable owner, and SLA. |

### 23.2. Log Example Without Credentials

~~~json
{
  "eventType": "ROLE_ASSIGNMENT_VERIFIED",
  "eventId": "iga-evt-20261201-042",
  "traceId": "mover-person-1042-20261201",
  "assignmentId": "role-asg-9042",
  "subjectId": "person-1042",
  "engagementId": "EMP-5812",
  "roleId": "finance-report-reader",
  "roleVersion": 4,
  "scope": "finance-department",
  "assignmentSource": "MOVER_POLICY",
  "policyId": "workforce-access-v7",
  "approvalRef": "access-request-810",
  "targetSystem": "finance-portal",
  "targetAccountId": "app-user-882",
  "action": "GRANT",
  "result": "VERIFIED",
  "effectiveAt": "2026-12-01T08:00:00+07:00",
  "verifiedAt": "2026-12-01T01:04:00Z"
}
~~~

The fields, IDs, and data above are an **illustrative schema**, not an event standard from RBAC, SCIM, or any specific IdP. When storing personal info or sensitive access data, apply **data minimization, log access control, encryption, integrity protection, and valid retention schedules**.

Never log passwords, API tokens, refresh tokens, private keys, cookies, or MFA codes to prove an assignment. Audits must reference **commands and outcomes**, without reusable credential values.

## 24. Metrics Evaluating Role Assignment Quality

| Metric | Suggested Measurement | Goal |
| --- | --- | --- |
| **Rate of roles with clear owners and permissions** | Roles with valid business owner, scope, and mapping ÷ catalog roles. | Reduce orphan/vague roles. |
| **Rate of assignments with valid basis** | ACTIVE roles with matching source, eligibility, approval ÷ total checked assignments. | Prevent out-of-band provisioning. |
| **Rate of verified assignments** | Assignments whose target entitlements match expected state ÷ total processed. | Separate command sent from execution. |
| **Joiner provisioning latency** | Time from allowed activation time to verified target access. | Ensure timely readiness. |
| **Mover revocation latency** | From `effectiveAt` until old role is verified gone. | Reduce privilege creep. |
| **Leaver revocation latency** | From termination until target accounts/roles are verified within scope. | Reduce residual access. |
| **Overdue assignments count** | Expired roles still active without renewal basis. | Reduce lingering temporary access. |
| **SoD conflicts count** | Conflicting role/activity combinations detected and unresolved. | Control fraud/escalation. |
| **Timely review completion rate** | Assignments reviewed with decisions and actioned ÷ total due. | Ensure access remains necessary. |
| **Role/app drift count** | Differences between expected vs. actual assignments and effective permissions. | Catch manual edits/connector errors. |
| **Rate of workload access with owners** | Machine roles with valid principal, owner, purpose, scope ÷ total in scope. | Prevent orphan service accounts. |
| **Overdue provisioning exceptions** | Failed or unverified grant/revoke commands past SLA. | Reduce security debt. |

Metrics must be reported with **system scope, denominator definition, verification method, and exceptions**. Do not claim "100% access revoked" if apps lack connectors or sessions/API credentials remain unobservable.

## 25. Role Assignment Design and Operations Checklist

1. Have you distinguished **subject, engagement, account, role, permission, session, and entitlement**?
2. Does each role have a **durable ID, owner, permission description, scope, policy, and version**?
3. Does role assignment rely on **trusted HRIS/contract sources**, the exact subject, and effective windows?
4. Do you separate **birthright**, request-based, temporary, privileged, and workload roles?
5. Does the workflow verify eligibility, least privilege, **SSD/DSD**, independent approval, and self-approval risks?
6. When using role hierarchies, are **effective permissions** and SoD impacts of inherited rights computed?
7. Do you distinguish direct role assignments from directory/IdP Groups and application-local entitlements?
8. Does the SCIM connector properly support the provider's Groups or role attributes; are separate APIs handled where needed?
9. Does **Joiner** activate on the exact Start date, for the right person, with accurate baseline rights?
10. Does **Mover** **add new roles and revoke old roles**, including local assignments and related sessions/tokens?
11. Does **Leaver** disable accounts and revoke roles, groups, privileges, and non-SSO access paths?
12. Do temporary/JIT assignments have **`effectiveAt`, `expiresAt`**, revocation mechanisms, and periodic reviews?
13. Do service accounts and workloads have technical owners, minimum roles, credential lifecycles, and decommission workflows?
14. Are stale events, duplicates, timeouts, ETag/concurrency, and **preventing stale retries from re-granting after Leaver** handled?
15. Do you reconcile **expected assignments against actual roles, groups, sessions, and effective permissions** per application?
16. Do unverified cases have an **owner, risk level, remediation SLA, and mitigation measures**?
17. Can you trace from an HRIS event/access request to policy, approval, provision/revoke commands, and target evidence without storing raw credentials?
18. Are residual access, overdue roles, SoD conflicts, JML latencies, and access review quality measured?

**Takeaway:** **Role assignment in RBAC is a conditional, lifecycle-governed relationship between a subject and a role**, not merely adding someone to a group. To grant the right access, IAM must verify **the right person, engagement, role, scope, approval, and duration**. Across **Joiner–Mover–Leaver**, the system must recompute expected access, grant new access and **revoke old access**, check SoD, reconcile across **IdP, directory, SCIM/applications**, and address related sessions/tokens and service permissions. Only when actual permissions in target systems match policy with audit evidence can an organization affirm that role assignment is governed and residual access is minimized.
