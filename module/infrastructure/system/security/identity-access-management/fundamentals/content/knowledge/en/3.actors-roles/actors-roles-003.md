# Administrator

## Lesson objectives

In IAM, an administrator is a subject performing administrative activities such as creating accounts, configuring authentication, granting permissions, or operating the identity system. These activities can affect the access rights of many people and workloads, so they need to be constrained by duty, scope, and time.

A tenant administrator is not implicitly permitted to administer the entire platform. Someone permitted to reset MFA methods is also not necessarily permitted to approve administrative privileges. Proper design must determine **which objects** an administrator may administer, **by which actions**, and **under what conditions**.

After this lesson, you will be able to:

- Distinguish administrator, administrative account, role, and privilege.
- Partition identity administration responsibilities by specific scope.
- Identify sensitive permissions that can create indirect escalation capabilities.
- Describe the lifecycle of granting, activating, using, and revoking privileges.
- Apply authentication, authorization, separation of duties, and auditing to administrative operations.

## 1. An administrator is an actor, not a default omnipotent permission

An **actor** is a party participating in an operational flow. In this lesson, an administrator is an actor performing administrative duties. In implementation, the system identifies the actor via a principal—the subject representation used for authentication and permission evaluation.

A person may use a regular account to read documents and a separate administrative account to configure IAM. Another system may use the same principal but only allow activating privileges within a session or context meeting conditions. Regardless of the choice, the acting person must be distinguished from the active set of permissions.

| Concept | Meaning | Example |
|---|---|---|
| Administrator | The human responsible for performing the work | Ha in the IAM operations team |
| Account or principal | System identity used to identify the subject | `principal-admin-27` |
| Administrative role | Set of permissions organized by duty | Tenant A user administration |
| Privilege | Capability to perform a sensitive action | Granting roles, resetting MFA, modifying IdP configuration |
| Scope | Objects that the permission can affect | Tenant A, an application, an environment |
| Usage conditions | Constraints for the permission to apply | Recent authentication, currently activated privilege, valid approval |

The role name `admin` does not fully describe these elements. Two products can use the same name while allowing very different actions.

An administrator must still be authenticated and authorized. There should not be a blanket rule like “if admin, skip all policies” if the system needs to maintain tenant isolation, separation of duties, or protection for certain special accounts.

## 2. Common administrative responsibilities

A platform might divide the work as follows. The names below are an illustrative organization, not a mandatory set of roles for every system.

| Role by duty | Typical work | Limits to define |
|---|---|---|
| Account administration | Create, disable, update accounts | Account types, organizational units, tenants; whether privileged accounts can be affected |
| Help desk | Assist with unlocking and access recovery | Requester verification process and escalation cases |
| Authentication administration | Configure MFA, sessions, login policies | Applicable applications or groups; authority to create exceptions |
| Authorization administration | Manage roles, memberships, and permission assignments | Grantable permission set, target recipients, and resource scope |
| Identity federation administration | Configure SSO, OAuth/OIDC, SAML, or identity sources | Accepted IdPs, attribute mapping, recipients, and trust scope |
| Workload identity administration | Provision identities, credentials, and permissions for services | Workload, environment, owner, intended purpose |
| Privileged system administration | Operate critical infrastructure or platform components | Environment, duration, access mechanism, and change control |
| Auditor | View and evaluate activity history | Read access to evidence; separated from ability to modify or delete evidence |

One person may hold multiple roles in a small organization. Even then, it is necessary to identify where permissions concentrate and add controls for high-risk operations. Creating multiple role names and giving all of them to the same person does not create independence on its own.

### IAM administration does not automatically mean reading business data

Permission to manage accounts and permission to read customer records can be separated. A tenant administrator may be allowed to invite users without being allowed to export all tenant documents.

However, indirect capabilities must also be considered. Someone who can grant themselves read permission, change login mechanisms, or modify applications can create a path to data even without standing read permission. Separating role names is only meaningful when these indirect paths are also controlled.

## 3. Administrative permissions can create new permissions

Some privileges act directly on the system’s protective mechanisms. This is why IAM administration has a larger impact than many ordinary business operations.

Examples:

- Assigning an administrative role to oneself or another account.
- Resetting the password, MFA, or recovery methods of a highly privileged person.
- Creating a new credential for a workload that has production permissions.
- Modifying group mappings from an external IdP to internal roles.
- Approving an application or delegation relationship with broad permissions.
- Modifying session policies, disabling checks, or removing audit records.

Not every operation in this list is always permitted by a specific role. The point to analyze is **which subsequent permissions this action can lead to**.

### Permission to grant is not the same as permission to use

An authorization administrator may be permitted to grant business roles to others without being permitted to perform those business actions themselves. Therefore, you should not apply only a simplistic rule “allowed to grant any permission one already holds”.

It must be defined separately:

```text
Who is allowed to grant permissions?
  -> Which roles or permissions may be granted?
  -> To which types of subjects?
  -> In which tenants, applications, or resources?
  -> With what duration and conditions?
  -> Does another person’s approval need to be required?
```

The set of grantable permissions is part of administrative authorization policy. It must be controlled independently of the administrator’s own resource usage permissions.

## 4. Principle of least privilege for administrators

Least privilege means granting the capability needed for the duty, on the right objects, and for the needed time. For administrators, multiple dimensions must be considered simultaneously:

| Limiting dimension | Example |
|---|---|
| Action | Permitted to disable regular accounts, but not modify MFA policy |
| Target | Permitted to support employees in one unit, cannot affect privileged accounts |
| Tenant or resource | Permitted to administer tenant A, cannot administer tenant B |
| Environment | Permitted to operate staging, does not automatically have production permissions |
| Time | Permission activated for a time-limited incident handling session |
| Context | Sensitive operations require re-authentication and appropriate approval |

RBAC can be used to organize sets of administrative permissions. ABAC can add conditions on tenant, target account status, duration, or authentication level. A role name is just one input and does not replace the remaining constraints.

For example, the `tenant-user-admin` role may allow Ha to create regular members in tenant A. It does not need to allow Ha to manage platform-wide IdP federation, modify senior administrators’ roles, or create API keys for the payment service.

## 5. Authentication and administrative sessions

Due to their large potential impact, administrative sessions need usage conditions commensurate with the risk level. Components commonly considered include MFA, re-authentication for critical operations, session lifetime management, and credential protection.

### Separating daily activities and administrative activities

One organizational approach is using separate accounts for daily work and administration. Another approach is activating administrative roles only when needed. The goal is to reduce the time privileges remain active and clarify usage context.

Separate accounts still require protection, provisioning, and revocation processes. If two accounts share a compromised credential or the same weak recovery path, separating accounts does not solve the risk on its own.

### MFA does not replace permission checks

Ha completing MFA does not mean Ha can modify every tenant. The system must still check the action, target resource, and currently active privileges.

For operations requiring high authentication assurance or recent authentication, the application must properly interpret evidence from the authentication mechanism. A client-sent `mfa=true` field is not evidence. SSO also does not automatically open administrative permissions across every application a user can log into.

### Account recovery is also a sensitive administrative path

Resetting MFA or adding a recovery method can allow another person to take over an account. The help desk must not rely solely on the caller knowing an email, title, or employee ID to allow recovering a privileged account.

Processes need to verify the requester at an appropriate assurance level, limit the targets support staff can affect, and keep audit trails. High-privilege accounts may require escalation or independent approval per policy.

## 6. Privilege lifecycle: eligibility, activation, usage, revocation

**Privileged Access Management — PAM** is a set of capabilities for managing privileged access, which may include time-bound permission grants, credential management, session controls, and auditing. Some systems use privileged identity management concepts to distinguish eligible permissions from active permissions. Specific names and features depend on the product.

```mermaid
flowchart TD
    A[Identify duty and scope] --> B[Approve eligible permissions if applicable]
    B --> C[Request privilege activation]
    C --> D[Verify identity, conditions, and approval]
    D --> E{Permitted to activate?}
    E -->|No| F[Deny]
    E -->|Yes| G[Privilege active within scope and duration]
    G --> H[Execute and log operations]
    H --> I[Expired or revoked]
    I --> J[Reconcile active permissions and sessions]
```

**Eligibility** does not mean the permission is already active. **Activation** also does not mean every operation is permitted: each API must still enforce the limits of the permission.

Upon expiration, the system must determine the impact on open sessions, tokens, caches, and administrative sessions. If an API continues accepting permissions embedded in an old token until the token expires, closing the activation record does not guarantee the privilege loses effect immediately.

An operation creating a long-lived permission during temporary activation can leave effects after the session ends. Policy needs to control the granted permissions, duration, owner, and approval conditions of such changes; not only the administrator’s login duration.

## 7. Separation of duties and change control

**Separation of duties — SoD** divides permissions or steps that would create unacceptable risk if concentrated in a single party.

For example, the person proposing a senior administrative role grant must not self-approve that request. A system operator must not simultaneously have full permission to delete audit evidence of their own activities.

Independence must be evaluated at the level of the responsible person or unit when the business requires it. Two accounts controlled by the same person do not create independent approval simply because they have different IDs.

### Approvals must be bound to specific content

An overly generic approval “allow permission change” can be misused. An approval result should be bound to:

- The subject being granted or revoked permissions.
- Roles, permissions, and resource scope.
- Tenant, environment, and duration.
- Requester, approver, and effective conditions.
- The reviewed change content or request version.

If the executor changes the role from `reader` to `platform-admin` after approval, the system must not continue treating the old approval as valid. Single-use enforcement, expiration, or re-approval depends on workflow design.

Not every operation requires two approvers. The level of control should match the impact, but paths that create high privileges or alter trust sources must be clearly identified.

## 8. Example: member administration in a multi-tenant platform

Suppose a platform has tenant A and tenant B. Ha is granted a user administration role for tenant A, with these limits:

- Permitted to invite and disable regular members in tenant A.
- Permitted to assign `reader` or `editor` roles in tenant A.
- Not permitted to self-escalate or modify protected administrative accounts.
- Not permitted to assign platform administrator roles.
- Not permitted to affect tenant B’s accounts or resources.

This policy differs from giving Ha an `isAdmin=true` flag and bypassing the remaining checks.

### A permission grant request

Ha wants to grant `editor` to Minh in tenant A for a policy-permitted duration. The server must evaluate at minimum:

```text
subject:
  principal = authenticated Ha
  administrative privilege = currently active

action:
  role_assignment:create

target:
  principal = Minh
  tenant = A
  role = editor
  duration = requested value

conditions:
  Ha is allowed to administer the target in tenant A
  editor belongs to the set of roles Ha is allowed to grant
  duration and scope do not exceed policy
  does not violate self-escalation or separation of duties
  valid approval exists if this type of change requires it
```

Information about Ha must come from properly verified credentials or sessions. Current roles, delegated scope, and account status must come from authoritative sources. The client can send the request about the desired target and role, but cannot determine on its own that those facts are permitted.

Processing pseudocode:

```text
function grantRole(request):
    actor = requireAuthenticatedPrincipal(request)
    change = validateRequestedRoleAssignment(request.body)

    transaction:
        currentState = loadAuthoritativeAdministrativeState(actor, change)
        approval = loadAndVerifyRequiredApproval(currentState, change)

        decision = evaluateAdministrativePolicy(
            actor,
            "role_assignment:create",
            change,
            currentState,
            approval,
            trustedAuthenticationContext(request)
        )

        if decision != PERMIT:
            denyAdministrativeChange()

        applyRoleAssignment(change)
        persistRequiredAuditEvent(actor, change, decision)

    return success
```

This is responsibility pseudocode, not complete code. The persistence mechanism must ensure critical state is not modified contrary to the decision before writing, using transactions, version control, or an appropriate equivalent. Mandatory audit records must be guaranteed alongside the change, such as durably storing the event in the transaction and forwarding it to the audit store.

If Ha changes `tenant=A` to `tenant=B`, changes the role to `platform-admin`, or picks herself as the target to escalate privileges, the request must be re-evaluated on the actual submitted content and denied under the corresponding policy.

### Protect all change paths

Hiding administrative buttons only assists the UI. Direct APIs, bulk imports, CLIs, background jobs, and support tools must all be subject to appropriate controls. A member-list import API can become a bypass path if it does not enforce the same role-granting limits as the regular API.

## 9. Administrators, IdPs, and workload identities

Administering SSO or OAuth/OIDC configurations can change which sources the application trusts. For example, adding an uncontrolled issuer or mapping every `admin` group from a partner to platform administration can open unintended permissions.

Configuring identity connections must be separated from deciding all business permissions. Changes to trust sources, keys, client applications, or attribute mappings must be treated as sensitive changes with appropriate scope and auditing.

Workloads such as automated account provisioning services can also hold administrative privileges. They need dedicated identities, owners, scopes, and revocation mechanisms; do not use a shared personal administrative account for all tasks.

If a workload acts on behalf of a user, the system must check the delegation relationship and distinguish the workload identity from the represented user. If it runs with system-granted permissions, those permissions must be clearly described. Do not infer administrative permissions from a service name or a self-declared `actingUser` field.

## 10. Emergency access and auditing

### Emergency access

A **break-glass** mechanism may be designed to recover when normal administrative flows are unavailable. It must be defined in advance: who may use it, under what conditions, how credentials are protected, and how they are revoked after the incident.

This mechanism must consider dependencies that could fail together, such as the IdP or the approval system. At the same time, its usage must be detected, recorded, limited by design, and reviewed post-incident. Do not let an emergency exception become a routine login path without accountability.

### Audit evidence

An administrative event typically needs to record:

- Who performed it, with which principal; whether a workload or delegation relationship was involved.
- Action, target object, tenant, and scope.
- Before-and-after change content at an appropriate level, avoiding logging secrets.
- Timestamp, outcome, request ID, and approval basis when present.
- Privilege activation context or relevant authentication level.

Do not log passwords, OTPs, private keys, tokens, or session cookies. The audit store must be protected against unauthorized modification or deletion; operational permissions and evidence management permissions should be appropriately separated.

If an administrator has very high infrastructure permissions, restricting only inside the application UI may not protect logs or data from all access paths. Effective permissions across storage, operating system, and platform layers must be evaluated along with corresponding evidence protection mechanisms.

## 11. Scenarios to analyze yourself

| Scenario | What to identify |
|---|---|
| Tenant A admin can modify tenant B | Administrative scope is not adequately enforced |
| Someone only granted `reader` can self-grant `platform-admin` | Grantable permission set and target recipients are not restricted |
| Help desk resets an administrator’s MFA from just a phone call | Recovery process does not ensure the right person and proper authority |
| Temporary permission expires but API still accepts the old token | Must examine actual lifetime and effective revocation mechanisms |
| Approval to grant `reader` is used to grant `editor` | Approval is not bound to the change content |
| One person uses two accounts to self-request and self-approve | SoD control does not ensure required independence |
| Automated job uses a shared personal administrative credential | Lacks dedicated workload identity and accountability |
| Administrator can delete logs of their own operations | Audit evidence is not appropriately protected |

When describing an administrator, explicitly state the subject, permitted actions, affectable objects, grantable permission set, and usage conditions. Managing those limits throughout the entire lifecycle keeps privileges serving the work while maintaining least privilege and accountability.
