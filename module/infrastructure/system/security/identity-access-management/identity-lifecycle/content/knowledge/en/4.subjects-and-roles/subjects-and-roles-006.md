# Administrator in IAM: Administrative Roles, Privileges, and Access Lifecycle

A support agent can view user profiles to resolve requests. An **Administrator** can create new accounts, modify groups, grant permissions, configure sign-in policies, or manage systems. Because administrative operations can affect many subjects simultaneously, misassigning Administrator permissions or failing to revoke them on time can create far greater risk than ordinary user access.

In **Identity and Access Management (IAM)**, **Administrator** is not simply the name of an account or a "full access" label. It is an **administrative role or set of privileges** granted to a specific subject within policy-permitted **resource scope**, **actions**, **duration**, and **conditions**. An organization may have several types of Administrators: identity admin, application admin, infrastructure admin, security admin, and emergency admin.

Managing this role must tie into the **Joiner–Mover–Leaver (JML) identity lifecycle**: verifying who needs permissions, granting the right level, reviewing after duty changes, and fully revoking when no longer needed. Technologies such as **IdP, SSO, SCIM, RBAC/ABAC, Privileged Access Management (PAM)**, and audit logs help enforce that process.

## 1. What Is an Administrator?

An **Administrator** is a subject or role granted the capability to manage resources, system configurations, identities, access permissions, or operational mechanisms beyond the rights of ordinary users.

Typical operations include:

- Creating, locking, activating, or recovering accounts.
- Granting, modifying, or revoking roles or group memberships.
- Configuring sign-in, MFA, session, and conditional access policies.
- Managing applications, cloud resources, network configurations, secret vaults, or databases.
- Viewing operational logs, handling incidents, and making changes affecting multiple users.

Not every Administrator is allowed to do all of the above. **A role name only has meaning when you know the exact permissions and scope the system assigns to it.** For instance, a project Administrator may manage members of that project without being allowed to modify organization-wide IAM configuration.

### 1.1. Distinguishing Subject, Account, Role, and Privilege

| Concept | Definition | Example |
|---|---|---|
| **Subject** | Person or workload requesting to perform an action. | Signed-in operations staff member. |
| **Identity** | Record identifying the subject and linking attributes, relationships, and history. | Employee profile with a stable identifier. |
| **Account** | Sign-in object or entity recognized by a target system. | IdP account and account in an application console. |
| **Role** | Set of permissions designed to support a responsibility. | `IAM-Helpdesk-Admin`. |
| **Privilege / entitlement** | Right to perform a specific action on a resource. | `users.disable`, `roles.assign`. |
| **Administrator** | Role or subject granted one or more administrative privileges. | Member of an application's administrative group. |
| **Authorization** | Decision to allow or deny an action in the current context. | Allow locking users within the assigned department. |

An employee may sign in with a **standard account** for daily work and only use a **temporary administrative session/privilege** when handling approved tasks. Some systems use separate administrative accounts; others use the same identity with a time-bound privilege elevation workflow. Implementations differ, but it must be possible to trace the **real subject, permissions used, and business reason**.

### 1.2. Administrator Does Not Mean Super Administrator

An Administrator role must be read alongside its **administrative boundary**:

- **Resource scope:** entire organization, one tenant, unit, project, application, cluster, or database.
- **Operation type:** read configuration, view logs, create users, grant permissions, modify policies, or delete resources.
- **Environment:** development, staging, or production.
- **Managed targets:** internal accounts, customers, contractors, or workloads.
- **Duration/conditions:** standing rights, session-activated rights, or rights valid only when MFA and approvals meet requirements.

**Super Administrator / Global Administrator / Root** in many products is a very broad role, yet exact permissions and recovery mechanisms depend on the product. Do not assume all roles named "admin" are equivalent, or that a role named "root" in one system is the sole object managing the entire organization.

## 2. Common Types of Administrators

| Administrative Role | Common Responsibilities | Boundaries to Define |
|---|---|---|
| **Identity Administrator** | Manage identities, accounts, groups, and parts of provisioning/revocation. | Which object types can be edited; allowed to assign privileged roles? |
| **Helpdesk Administrator** | Reset authenticators, unlock accounts, handle support tickets. | Only users in support scope; restrict operations on higher-tier admins. |
| **Application Administrator** | Configure an application, manage internal users and roles. | Only assigned application/tenant; separate business data from configuration. |
| **Infrastructure / Cloud Administrator** | Manage servers, networks, workloads, clusters, or cloud resources. | Subscription/project/account, region, environment, and resource type. |
| **Database Administrator (DBA)** | Manage databases, backups, performance, and data access grants. | Distinguish data infrastructure admin from reading all sensitive data. |
| **Security Administrator** | Administer security tools, policies, alerts, or parts of access control. | Cannot simultaneously delete their own audit trails. |
| **Privileged / Emergency Administrator** | Handle critical incidents or recover when normal access flows fail. | Conditional activation, heightened monitoring, and post-incident review. |
| **Delegated Administrator** | Administer a subset of users or resources on behalf of higher-level owners. | Prevent scope bypass, e.g., department admin cannot edit external users. |

These names are **conceptual categories**, not a standard role list configurable identically across every IdP or application. Actual roles must be designed from business requirements, system capabilities, and separation of responsibilities policies.

### 2.1. Centralized Administration and Delegated Administration

**Centralized administration** is typically reserved for configurations with system-wide impact, such as setting up identity sources or organization-level MFA policies. **Delegated administration** allows a unit lead to perform operations within that unit's boundaries.

For example, a Helpdesk lead in Region A can lock employee accounts in Region A, but must not grant themselves Global Administrator. Checking only the `helpdesk-admin` role while ignoring **target user scope** leaves out a critical policy condition.

Delegation must be paired with:

1. Transparent resource scope.
2. List of permitted operations.
3. Limits on which targets can be created, edited, or assigned roles.
4. Ability to log the acting subject and the delegating person/authority.
5. Expiration time or delegation revocation events.

## 3. Why Do Administrator Permissions Carry High Risk?

Administrative privileges act upon the **control plane** of a system. A compromised report-reading account can expose the dataset that account may view. A compromised administrative account can alter policies, grant permissions to many other accounts, create new access keys, or disrupt services.

Typical risks:

- **Privilege escalation:** a subject obtains higher privileges through a vulnerability or authorization misconfiguration.
- **Privilege accumulation / privilege creep:** permissions granted for an old assignment remain after changing roles.
- **Excessive privilege:** granting organization-wide privileges for a task needing only single-application scope.
- **Shared administrator account:** multiple people share one account, making individual accountability difficult.
- **Persistent privileged access:** standing admin privileges even when the task occurs only a few hours per month.
- **Orphaned privileged identity:** an employee leaves or a workload is decommissioned, yet privileged accounts/credentials remain valid.
- **Toxic combinations:** one person can both create a request and approve it, or both administer and delete their own history.
- **Indirect privilege:** an account not named Administrator can edit groups, role policies, trust relationships, or secrets to gain admin rights.

Therefore, checking whether an account holds a role named `Administrator` is **not enough**. Effective permissions must be computed across direct roles, inherited groups, attribute policies, tokens, delegations, and indirect capabilities.

## 4. Designing Administrator Permissions with RBAC and ABAC

### 4.1. RBAC: Granting Purpose-Built Role Permissions

In **Role-Based Access Control (RBAC)**, permissions are grouped into roles. Users or service principals receive roles based on verified need.

For example, an organization might design:

```text
role: helpdesk-user-operator
  users.read
  users.unlock
  users.reset-mfa

role: iam-role-manager
  groups.read
  groups.manage-membership
  roles.assign-approved

role: security-auditor
  audit.read
  policies.read

role: platform-deployer
  deployments.create
  deployments.rollback
```

This is an **illustrative permission model**, not valid permission names shared across all products. The `roles.assign-approved` permission also requires a policy specifying **which roles can be assigned to whom**, rather than treating all role assignments equally.

Good design builds roles around **actual task sets**, then checks whether every permission is necessary. If a Helpdesk Administrator only needs to unlock accounts, adding permission to modify tenant-wide MFA policy exceeds need.

### 4.2. ABAC: Decisions Based on Attributes and Context

In **Attribute-Based Access Control (ABAC)**, decisions can depend on attributes of:

- **Subject:** admin group, position, unit, HR status, authentication level, risk attributes.
- **Resource:** tenant, owner, environment, data sensitivity, application group.
- **Action:** view, update, disable, assign role, delete, export data.
- **Context:** time, access origin, device state, MFA assurance level, or approval ticket.

Example policy expressed in natural language:

> Allow a support department Administrator to lock accounts of users **in the same unit** when the session has authenticated with appropriate MFA, but disallow locking privileged admin accounts or self-assigning higher-tier admin roles.

RBAC defines **general operation groups**; ABAC constrains **specific cases**. Both models can be combined to avoid role explosion while still enforcing scope.

### 4.3. Example Authorization Decision Matrix

| Subject | Action | Target | Decision | Reason |
|---|---|---|---|---|
| Region A Helpdesk Admin | Unlock account | Region A non-privileged user | Allow if policy met | Within duties and scope. |
| Region A Helpdesk Admin | Unlock account | Region B user | Deny | Exceeds delegated scope. |
| Region A Helpdesk Admin | Assign Global Admin | Self | Deny | No privilege escalation rights. |
| Security Auditor | Read access records | Authorized logs | Allow | Read-only, for inspection. |
| Security Auditor | Delete audit logs | System logs | Deny | Protect evidence integrity. |
| Staging Cloud Admin | Modify production config | Production cluster | Deny | Wrong environment. |
| Privileged Operator | Modify production config | Approved resource | Allow within valid JIT session | Approved, MFA, and time-bound. |

Actual decisions also depend on policy precedence, inherited permissions, deny rules, and application enforcement. An "allow" policy in one place does not guarantee bypassing a "deny" policy at another layer.

### 4.4. Principles for Controlling Administrative Grants

A sound model typically satisfies these conditions:

- **Least privilege:** permissions cover only required operations and resources.
- **Need to know / need to operate:** clear business reason for data access or admin operations.
- **Separation of Duties (SoD):** separate requester, approver, and reviewer in sensitive situations.
- **Explicit approval:** high privileges are granted by authorized approvers through a defined process.
- **Time bound:** special privileges are granted with a time limit and expire automatically when need ends.
- **No self-escalation:** an administrator cannot grant themselves additional rights beyond their assigned level.
- **Traceability:** know which identity acted, on whose behalf, why, and with what outcome.

## 5. Administrator Lifecycle under Joiner–Mover–Leaver

For Administrator rights, the **identity lifecycle** has two coupled layers: the lifecycle of the **identity/account** and the lifecycle of **privileged entitlements**. An active employee may no longer need admin rights, requiring an **entitlement Mover** even though the user account remains active.

```mermaid
flowchart TD
    N["Joiner: verify personnel and duties"] --> B["Provision baseline account/permissions"]
    B --> Q{"Valid administrative need?"}
    Q -->|"Yes"| A["Approve, bound scope, and assign role"]
    Q -->|"No"| U["Standard permissions only"]
    A --> V["MFA, JIT/PAM, logging, and review"]
    V --> M["Mover: change role/project"]
    U --> M
    M --> R["Recompute target permissions"]
    R --> D["Revoke old permissions, grant approved new ones"]
    D --> C["Reconcile effective rights in target systems"]
    C --> X{"Leaver or need ended?"}
    X -->|"No"| V
    X -->|"Yes"| L["Block access, revoke roles/sessions/tokens"]
    L --> F["Readback, audit, handle exceptions"]
```

### 5.1. Joiner: Granting Admin Access After Verification and Approval

Suppose An joins the operations team tasked with managing an internal application. The workflow may include:

1. **Verify identity** from an authoritative source: HR record, contract, or verified collaboration workflow.
2. **Validate administrative need**: the manager specifies actual tasks, environments, and systems requiring access.
3. **Classify privilege:** read-only config, account support, or modifying production resources?
4. **Risk-based approval:** sensitive resources require review by the application owner or security team per policy.
5. **Grant exact role and scope:** via IdP groups, direct application roles, or PAM/JIT.
6. **Enforce strong authentication:** apply MFA, preferring phishing-resistant methods where supported, and require additional verification upon elevation.
7. **Record evidence:** granted identity, approver, reason, timestamp, specific permissions, and review/expiration date.
8. **Readback** at the target application to confirm granted permissions match and do not exceed the request.

Do not infer that "employee belongs to IT" is enough to automatically grant all administrative rights. Someone handling account support may not need server management rights or access to read business data.

**Account status does not equal permission status:** an account may be pre-created before start date without being permitted for use; admin rights may be staged in PAM yet activated only after conditions are satisfied.

### 5.2. Mover: Changing Roles Must Revoke Old Privileges

Six months later, An transfers from operations to the audit team. An may remain a valid employee yet no longer has a reason to modify production configurations.

The proper flow is:

- Authoritative source updates department, role, and transition date.
- IAM determines the **new target permission set**, including log reading and appropriate inspection rights.
- The system **revokes** infrastructure admin groups, direct cloud/application roles, eligible JIT activations, and outdated exception permissions.
- Grant read-only audit permissions per policy and approval.
- Verify An no longer holds modification rights, including via inherited groups, separate admin accounts, or old API tokens.

Conceptually:

```text
Permissions to grant  = New target permissions - Current permissions
Permissions to revoke = Current permissions - New target permissions
```

This is a conceptual comparison. Real systems must account for inherited rights, deny policies, time-bound exceptions, and per-application capabilities.

If handover requires retaining access, the exception must have an **approver, reason, scope, and expiration**, with monitoring during the transition window. Avoid merely adding new permissions without removing old ones.

### 5.3. Leaver: Stopping Privileged Access on Time

When an employee leaves or a contract ends, the Leaver flow must prioritize high-impact privileges:

1. Receive verified termination event and effective timestamp.
2. Block login in the appropriate IdP/directory; disable separate admin accounts if present.
3. Revoke privileged group memberships, direct roles, admin delegations, production privileges, and PAM/JIT activation eligibility.
4. Terminate or revoke revocable sessions and tokens in supporting systems; handle sessions not directly managed by the IdP.
5. Revoke SSH keys, certificates, API keys, refresh tokens, or personal credentials tied to administrative privileges within inventory scope.
6. Review shared secrets the departing user could read; rotate as needed based on risk assessment.
7. Hand over ownership of resources, permission groups, integrations, and service accounts to prevent business disruption.
8. Read back state from each application and store evidence that access is genuinely blocked.

**Disabling IdP sign-in is insufficient to conclude all admin sessions have ended.** An application may have local accounts, unexpired access tokens, or login paths independent of SSO. The Leaver process must track residual privileges until resolved or recorded as owned exceptions.

### 5.4. Temporary Admin Privileges Also Have Their Own Lifecycle

Even if An does not change jobs, a single privilege elevation to fix a production incident needs a short lifecycle:

1. Receive elevation request and justification.
2. Verify requester eligibility, device/MFA conditions, and approval.
3. Activate privileges within resource and time boundaries.
4. Monitor operations according to risk level.
5. Revoke upon expiration or early completion.
6. Verify no sessions or access paths persist beyond the permitted window.

Thus, the privileged access lifecycle depends not only on **HR Joiner–Mover–Leaver** but also on **request, activation, usage, expiration, and revocation events for each privilege**.

## 6. Administrator Authentication and Access via IdP, SSO, and PAM

### 6.1. IdP and SSO

The **Identity Provider (IdP)** verifies identity; **Single Sign-On (SSO)** provides federated sign-in across applications via mechanisms such as SAML or OIDC. For Administrators, centralized authentication helps enforce consistent MFA and conditional access.

However, distinguish:

- **Authentication:** is this truly the recognized subject?
- **Authorization:** is that subject permitted to perform the specific administrative action?
- **Provisioning:** have the account, group, or role in the application been properly created, updated, locked, or deleted?
- **Session control:** are active administrative sessions terminated when permissions change or are revoked?

SSO does not independently decide whether an Administrator can delete an application or assign another role. That decision must be enforced by policy and the target system.

### 6.2. SCIM and Account Management

**SCIM** is a standard supporting the management of objects like User and Group between provisioning systems and target applications when both implement corresponding features. A Mover flow may update group membership via SCIM; Leaver may send an account disable request to supporting systems.

Yet SCIM does not guarantee:

- That all sensitive roles are represented or managed as SCIM groups.
- That all applications support SCIM or prevent local sign-in.
- That tokens, API keys, active sessions, or special accounts are automatically revoked.
- That a successful update command equals expected effective permission changes.

Therefore, **actual reconciliation/readback** at the target system remains essential.

### 6.3. PAM, PIM, and Just-in-Time Elevation

**Privileged Access Management (PAM)** comprises measures and tools to protect, monitor, provision, and control privileged access. Some systems also use **Privileged Identity Management (PIM)** to manage privileged role eligibility/activation and approval workflows.

**Just-in-Time (JIT)** grants/activates privileges only for the needed duration. Instead of keeping an account with 24/7 production admin rights, the system can require an elevation step during an incident.

A conceptual flow:

```mermaid
sequenceDiagram
    participant U as Operator
    participant ID as IdP / MFA
    participant PAM as PAM / Approval
    participant APP as Target System
    participant LOG as Audit

    U->>PAM: Request admin access, cite ticket/reason
    PAM->>ID: Verify identity and step-up authentication
    ID-->>PAM: Authentication result
    PAM->>PAM: Check policy, scope, approvals
    PAM->>APP: Activate time-bound privileges
    APP-->>PAM: Confirm status
    PAM-->>U: Permit operations within scope
    U->>APP: Perform administrative action
    APP->>LOG: Record event and outcome
    PAM->>APP: Revoke privilege at expiry / completion
    APP-->>PAM: Readback revoked
    PAM->>LOG: Store request, grant, revocation history
```

Depending on the product, PAM may manage session proxies, credential vaults, cloud role privileges, or IdP elevation workflows. What matters is aligning the design with **where permissions are actually enforced** and detecting revocation failures.

### 6.4. Step-Up Authentication and MFA for Sensitive Access

A normal login session may not provide enough assurance for highly sensitive operations. **Step-up authentication** requires additional authentication before granting admin privileges or performing special actions.

For Administrators, the organization may require:

- Strong MFA, preferring phishing-resistant methods when feasible.
- Devices and access conditions meeting security policy.
- Risk-appropriate administrative session lifetimes.
- Additional verification when changing IAM configurations or accessing sensitive resources.
- Terminating admin privileges or sessions when the granted time expires.

Passing MFA once does not remove the need for authorization checks at the API, CLI, or target application.

## 7. Separation of Duties and Preventing Self-Escalation

**Separation of Duties (SoD)** prevents a single subject from controlling steps that could lead to fraud or abuse of power.

Examples:

| Situation | Risk | Control Design |
|---|---|---|
| Admin submits and self-approves Global Admin for themselves. | Unmonitored self-escalation. | Require an independent approver; constrain assignable roles. |
| Admin changes access policy and deletes the log of that change. | Destroys detection/traceability. | Separate policy-writing rights from audit storage management; protect logs. |
| Service account creator self-grants unlimited production rights. | Overpowered machine with no review. | Scope/owner review workflow, restrict assignable rights. |
| Identity admin certifies access reviews for their own held rights. | Non-independent access certification. | Reviewer must be independent of the evaluated subject. |

SoD can be implemented via rules forbidding **holding two roles simultaneously**, or rules forbidding **performing two conflicting actions within the same workflow**, depending on need. Not every organization has staffing to separate every role completely; where exceptions apply, require clear approval, monitoring, and compensating controls.

### 7.1. Watch for Indirect Privileges

An Administrator allowed to **edit role definitions** can have greater impact than someone who can only assign approved roles. Someone able to modify trust policies or manage automation secrets can create pathways to gain privileges in other systems.

When reviewing effective permissions, check capabilities such as:

- Who can create or modify privileged groups?
- Who can change the approver of an access request?
- Who can issue new credentials for a broadly privileged service account?
- Who can edit policies or trusts to allow another workload access?
- Who can alter logging or security inspection mechanisms?

Ignoring indirect privileges can allow a role named "Operator" to possess capabilities equivalent to an Administrator.

## 8. Admin Accounts, Human Identities, and Service Identities

### 8.1. Regular Accounts vs. Separate Admin Accounts

Some organizations separate regular accounts (`user.anh`) from administrative accounts (`admin.anh`). This reduces performing daily work under privileged contexts, yet creates additional management requirements:

- Both accounts must link to the **same authoritative HR identity**.
- The Leaver workflow must lock **both the regular account and the admin account**.
- Admin rights must not outlive changes in job duties.
- Logs must show **which human** used the admin account at the time of the event.

Another design uses the same account but grants JIT privileges via a separate session. The choice depends on IdP capabilities, target systems, risk, and operational requirements; both approaches require lifecycle-based permission control.

### 8.2. Do Not Use Human Admin Accounts for Automation

Cron jobs, pipelines, services, or bots may need to perform administrative actions, yet should not use an individual Administrator's password. When that person leaves, automation can fail or silently continue operating with unrevoked credentials.

Instead, use a dedicated **service principal/workload identity** with a clear owner, purpose, permissions, and lifecycle. For workloads, authentication may use certificates, OAuth clients, workload federation, or managed secrets; **interactive human MFA is generally unsuitable for every automated run**.

Even when a service principal has "admin" rights in an application, you must still:

1. Verify the source workload and assign an owner.
2. Restrict scope and environment.
3. Prefer short-lived credentials or federation where possible.
4. Monitor abnormal credential usage.
5. Review and revoke when the workload changes purpose or stops running.

### 8.3. Emergency Accounts (Break-Glass)

Some systems need emergency access mechanisms when normal IdP, SSO, MFA, or PAM workflows are disrupted. **Break-glass** accounts help restore administrative capability during outages.

This must be a **pre-designed and pre-tested** exception with minimum permissions needed for recovery, secure credential storage, explicit activation conditions, monitoring, and post-use inspection. Steps may include:

- Clearly defining which situations permit activation.
- Ensuring emergency credentials/mechanisms do not fully depend on the very component experiencing the outage.
- Restricting eligible users and logging usage events.
- After the incident, inspecting changes, restoring normal configuration, and rotating related credentials as needed.
- Reviewing periodically to ensure the mechanism works without being abused.

Never use break-glass to bypass daily JIT workflows.

## 9. Reviewing, Auditing, and Detecting Residual Administrator Access

**Access review / certification** checks whether granted permissions remain appropriate for current duties, environment, and risk level. For privileged roles, review frequency and criteria usually need to be stricter than for ordinary permissions.

A useful review does not merely ask "Is this role still needed?" but also examines:

- **Identity and source status:** is the person still working/collaborating in the right role?
- **Scope:** does the role grant permissions across overly broad resources or environments?
- **Direct/indirect permissions:** are privileges inherited via groups, separate accounts, PAM, or service principals?
- **Actual activity:** have the special privileges been used recently, and is there a justified need?
- **SoD:** does this role conflict with other roles?
- **Exceptions:** who approved them, when do they expire, and have they been removed?
- **Evidence:** are reviewer, decision, and actual revocation results recorded?

An unused role is a signal for review, **not sufficient alone to conclude permissions must be deleted in every case**; it may be an approved contingency right. Conversely, frequent use does not prove the current permission scope is justified.

### 9.1. What Should Administrative Logs Record?

An audit record may include:

```json
{
  "eventId": "evt-admin-2048",
  "timestamp": "2026-11-23T10:15:00+07:00",
  "actor": "employee-0175",
  "account": "admin.anh",
  "action": "user.disable",
  "target": "account-0287",
  "scope": "business-unit-A",
  "authorization": {
    "role": "helpdesk-admin-A",
    "elevationRequest": "req-572",
    "decision": "ALLOW"
  },
  "result": "SUCCEEDED"
}
```

This is an **illustrative log sample**, not a mandatory API structure. A full audit process may also need the event source, authentication method, approver, ticket, elevation/revocation timestamps, and **verification outcome at the target system**.

Logs must be protected against unauthorized editing/deletion, properly time-synchronized, and access-restricted. Do not log usable passwords, tokens, or secrets solely for investigation convenience.

### 9.2. Metrics to Track

| Metric | What to Check |
|---|---|
| **Standing privileged accounts** | How many accounts hold permanent admin privileges, and why is it needed? |
| **Dormant admin assignments** | How many rarely/never used admin permissions need review? |
| **Privileged deprovisioning latency** | How long from effective Leaver/Mover until admin rights are actually blocked? |
| **JIT elevation compliance** | How many elevation sessions have a justification, approval, time limit, and revocation outcome? |
| **Orphan admin accounts** | Are there admin accounts missing a valid owner or unlinked to a source identity? |
| **Failed revocation tasks** | How many applications have not confirmed privilege removal? |
| **Access review completion** | How many admin roles/scopes have been confirmed by an authorized reviewer? |
| **SoD violations** | Are conflicting permission combinations active or held under exceptions? |

Separate the time when **permissions should expire**, when the IAM system sends commands, and when the application confirms access is blocked. Gaps between these milestones reflect residual access risk.

## 10. End-to-End Scenario: Employee Moves Out of an Admin Group

Suppose an enterprise operates a billing application and an analytics system. Binh used to be an Application Administrator for the billing application, able to edit configuration, create accounts, and assign roles for operations staff. After transferring to the analytics team, Binh only needs to read reports.

### Before Mover

```text
Identity: employee-binh
Regular account: binh
Admin account: admin.binh
Current permissions:
  - billing-app: configuration.write
  - billing-app: users.manage
  - billing-app: roles.assign-limited
  - report-app: reports.read
```

### Target Permissions After Mover

```text
Identity: employee-binh
New duties: data-analyst
Target permissions:
  - report-app: reports.read
  - report-app: dashboards.create
No longer permitted:
  - billing-app: configuration.write
  - billing-app: users.manage
  - billing-app: roles.assign-limited
```

### Processing Flow

1. HR confirms the role-change date.
2. IAM computes permissions based on the new role and valid approved exceptions.
3. The revocation workflow removes the IdP-linked admin group and direct roles in the billing application.
4. PAM disables eligibility to activate old administrative privileges.
5. The application handles issued sessions or tokens where supported, and verifies access is denied after revocation.
6. The application owner or delegate confirms Binh no longer holds billing privileges.
7. IAM stores completion evidence and continues tracking non-responsive applications.

Merely adding Binh to the `data-analyst` group while forgetting to remove `billing-admin` creates **privilege creep**. Deleting `admin.binh` while leaving service credentials or separate delegations tied to Binh's identity requires continued review and remediation.

### When Binh Leaves the Organization

Leaver must additionally inspect all accounts, direct permissions, separate admin accounts, groups, sessions, and personal tokens. Service accounts Binh created **do not necessarily get deleted along with him**, yet must have a current owner and have related secrets/access re-evaluated.

## 11. Designing a Verifiable Administrative Workflow

A good Administrator provisioning system distinguishes three things:

1. **Desired state:** per policy, who *should* have what permissions and when?
2. **Requested change:** which permissions has the system asked applications to grant or revoke?
3. **Actual state:** which permissions does the application currently recognize, including indirect paths?

Tracking only "request closed" can miss failed connectors or persistent old permissions.

```mermaid
flowchart TD
    E["Joiner, Mover, Leaver event<br/>or JIT request"] --> V["Verify source, identity, need"]
    V --> P["Compute target permissions<br/>RBAC/ABAC, scope, SoD"]
    P --> A{"Approval required?"}
    A -->|"Yes"| Q["Authorized approval"]
    A -->|"No"| D["Compare against actual permissions"]
    Q --> D
    D --> X["Provision / Revoke in each system"]
    X --> R{"Readback matches target?"}
    R -->|"Matches"| L["Record audit, complete or set review due"]
    R -->|"Error/drift"| H["Controlled retry<br/>and exception handling"]
    H --> R
```

For reliability, handle:

- **Idempotency:** re-running the same request does not create duplicate permissions or accounts.
- **Latency:** updates from HRIS, IdP, PAM, and target apps may arrive at different times.
- **Per-target failures:** app A revoking successfully while app B fails must be tracked separately.
- **Race conditions:** an older Mover event must not re-enable permissions after a newer Leaver event.
- **Safe rollback:** when provisioning fails mid-way, evaluate actual state and revocation options; avoid blind rollbacks that re-open invalid permissions.
- **Monitoring:** alert on overdue privileged grants, unowned accounts, and abnormal role assignments.
- **Clear accountability:** permission owner, approver, executor, and reviewer are explicitly recorded.

## 12. Common Administrator Design Mistakes

| Mistake | Why Dangerous | Correction |
|---|---|---|
| Every IT employee is a Global Admin. | One compromised account impacts the entire organization. | Split roles by duties, resources, and environments. |
| Helpdesk can assign any role. | Can self-escalate or create unauthorized admins. | Restrict to an approved role set; prohibit self-escalation. |
| Admin privileges stay on permanently for occasional incidents. | Extends window for privilege abuse. | JIT/PAM and session limits. |
| Sharing administrative accounts. | Cannot trace the actual acting individual. | Individual identities, delegation, and per-actor auditing. |
| Relying only on locking IdP to revoke. | Separate apps, keys, tokens, and sessions may remain valid. | Multi-system revocation and per-path verification. |
| Team transfers only add new roles. | Accumulates residual admin privileges. | Compute target permissions and remove old roles on effective date. |
| Letting admins self-approve their own permissions. | Breaks SoD independence. | Reviewer/approver must differ from the granted subject. |
| Checking only role name "Admin". | Misses indirect privileges via groups, policies, and secrets. | Compute effective permissions and review escalation paths. |
| Leaving admin-level service accounts unmanaged. | Automation can retain privileges after workloads stop. | Assign owners, inventory, federation/secret lifecycle, and reviews. |
| Skipping readback after revocation. | Commands may fail while reporting complete. | Readback, reconciliation, and exception tracking. |

## 13. Applied Exercises

### Scenario A: Urgent Access Request

An engineer only needs to restart a production workload for 30 minutes to fix an incident. The manager proposes granting Global Admin for three months "so they won't have to ask next time."

**Question:** Does the proposed role satisfy least privilege? Is there a solution that better bounds operations, resources, and time?

**Hint:** Identify the minimal permission to restart the specific workload, use a time-bound JIT/PAM workflow, enforce authentication and approval per policy, log audit trails, and verify revocation after the session.

### Scenario B: Departed Employee

An Administrator has left the company. The IdP account is locked, yet a SaaS application still holds a local admin account and an API token created by that person. The tracker shows "Leaver completed."

**Question:** What evidence is missing to conclude all permissions were revoked?

**Hint:** Inspect account status in the SaaS app, active sessions and tokens, direct/group roles, separate admin accounts, access-blocking timestamps, and verification results. Track remaining access paths separately until revoked.

### Scenario C: Delegated Administrator

A Helpdesk Administrator may unlock accounts belonging to Department A. When the API receives a request to unlock a Global Administrator in Department B, the system checks only that the caller has the `helpdesk-admin` role and accepts.

**Question:** Which conditions is the policy missing?

**Hint:** Beyond role, check **department/scope**, **sensitivity and target account type**, **action**, and rules prohibiting operations on privileged accounts. Successful authentication does not replace contextual authorization checks.

## 14. Self-Check List Before Granting Administrator Access

Use these questions for design or review:

1. Which subject is receiving access, and have they been verified from a trusted source?
2. Which specific task does the privilege serve, and are an owner and approver assigned?
3. Is scope bounded by application, tenant, environment, operation type, and resource?
4. Is there any path to self-escalate, assign higher roles, or edit policies beyond authority?
5. Is the privilege standing, or can it be activated JIT for a short duration?
6. Do MFA, device conditions, and session policies match sensitivity?
7. Are there SoD conflicts with other roles or inherited permissions?
8. Are logs tied to actor, decision, reason, and operation outcome?
9. Does the system know how to revoke related roles, groups, accounts, sessions, and credentials upon Mover/Leaver?
10. Is there application readback and a workflow to handle residual permissions?

## Conclusion

In the IAM **subjects and roles** model, an **Administrator** is a set of administrative capabilities granted to an identity within a defined scope. A valid Administrator does not necessarily have all permissions; roles must be bounded by **duties, resources, environment, duration, and approval policies**.

Managing Administrators requires simultaneously ensuring **strong verification**, **least privilege**, **separation of duties**, **privileged access monitoring**, and the **Joiner–Mover–Leaver lifecycle**. **IdP/SSO** supports authentication, **SCIM/connectors** can sync account states, **RBAC/ABAC** governs authorization, and **PAM/JIT** reduces standing privilege duration; ultimately, systems must **reconcile actual permissions and retain audit evidence**. When users change duties or leave the organization, old administrative permissions must be revoked across all related access paths to prevent **residual access**.
