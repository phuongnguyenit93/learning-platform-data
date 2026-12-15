# Active Directory in Directory Services and IAM Identity Lifecycle Management

**Active Directory (AD)** is Microsoft's directory and identity management technology, commonly deployed as **Active Directory Domain Services (AD DS)** to manage users, groups, computers, domain objects, and policies in enterprise Windows environments. AD DS supports authentication, directory information lookup, and centralized administration; consequently, it is often a core component of an **Identity and Access Management (IAM)** system.

In the **Joiner–Mover–Leaver (JML)** model, AD may be where new employee accounts are created, groups are updated on department transfers, and accounts are disabled with permissions revoked upon departure. However, **AD does not automatically cover every SaaS account, local application, SSO session, API token, or service account**. To minimize residual access, enterprises must coordinate AD with authoritative HR sources, an **Identity Provider (IdP)**, **SSO**, **SCIM/connectors**, **RBAC/ABAC** controls, reconciliation, and auditing.

## 1. What Is AD DS and What Problems Does It Solve?

Before centralized directory management, an enterprise might have had to create and manage accounts, groups, or permissions separately across numerous servers. AD DS provides a domain structure to manage **identity objects** and use them in authentication, authorization, and system administration.

| Need | Related AD DS mechanism | Example |
| --- | --- | --- |
| User identity | User object and directory attributes | Account `lan.nguyen` in the internal domain |
| Permission groups | Security groups and memberships | Group granted access to a shared folder |
| Device identity | Computer object | Domain-joined workstation |
| In-domain authentication | Kerberos and compatible mechanisms | Employee accesses internal services via domain |
| Directory lookup | LDAP/LDAPS and management APIs | Application looks up accounts by object ID |
| Policy enforcement | Group Policy within applicable scope | Security settings for domain-joined machines |
| Lifecycle management | Create, update attributes, disable, move OU, remove groups | Revoking access when an employee changes roles |

**Active Directory** is sometimes used as an umbrella term. When designing systems, distinguish **on-premises AD DS**, **Active Directory Federation Services (AD FS)**, and **Microsoft Entra ID** (the cloud identity service formerly called Azure AD). These products can integrate with one another, yet **are not the same directory or the same token/session mechanism**.

## 2. Foundational Active Directory Concepts

| Concept | Role | Notes |
| --- | --- | --- |
| **Domain** | Scope for identities, authentication, and domain administration | For example, `corp.example` is illustrative only |
| **Domain Controller (DC)** | Server providing AD DS services and holding a replica of domain data | Multiple DCs improve availability |
| **Forest** | Structural boundary of one or more domains sharing schema/configuration | Never treat every trust as unrestricted permission |
| **Organizational Unit (OU)** | Container to organize objects, apply GPOs, and delegate admin rights | An OU is not synonymous with a security group |
| **User object** | User account identity | Must verify whether the account remains valid per JML |
| **Computer object** | Computer identity in the domain | Has a separate lifecycle from human identities |
| **Security group** | Group usable in ACLs and permission checks | Nested memberships must be evaluated |
| **Group Policy Object (GPO)** | Set of policy configurations applied by scope | Does not replace application authorization |
| **Trust relationship** | Trust between domains/forests per configuration | Direction and scope of trust must be assessed |

AD DS uses identifiers such as **objectGUID**, **objectSID (SID)**, **distinguished name (DN)**, and **userPrincipalName (UPN)**. They serve different purposes; **never use display name or email as the sole persistent identifier** when correlating accounts across multiple systems.

An account may be renamed or moved to another OU while remaining the same underlying identity object. Conversely, deleting and recreating an account with the old login name does not mean it is the same object: SID/GUID and permission relationships may change.

## 3. How Does Active Directory Authenticate?

**Kerberos** is a primary authentication mechanism in AD DS environments. A user or computer can obtain **tickets** through the Key Distribution Center (KDC) on a Domain Controller, then present an appropriate ticket to a service accepting Kerberos.

```mermaid
sequenceDiagram
    participant U as User / device
    participant DC as Domain Controller / KDC
    participant S as Internal service
    U->>DC: Kerberos authentication request
    DC-->>U: Issues Ticket Granting Ticket if valid
    U->>DC: Requests service ticket for service S
    DC-->>U: Issues service ticket per policy
    U->>S: Presents service ticket
    S-->>U: Permits authentication if ticket is valid
    S->>S: Checks ACL/operation permissions
```

This diagram is conceptual only and omits full Kerberos cryptographic steps. **Successful authentication does not equal being granted all permissions**: the service must still enforce ACLs, roles, or application policies. AD also supports legacy protocols and scenarios where **NTLM** may still exist; organizations should evaluate and phase down legacy mechanisms as applications permit.

**LDAP is not synonymous with Kerberos**: LDAP is a directory access protocol used to read attributes/groups or perform binds via supported methods. When using LDAP, protect transport, lookup permissions, and credentials; prefer **properly configured LDAPS or StartTLS** when supported, avoiding sending credentials over unprotected connections.

## 4. Accounts, Attributes, and Groups in AD

A user object typically includes relevant attributes:

- `sAMAccountName`: legacy Windows-compatible logon name; subject to scope/format limits.
- `userPrincipalName`: UPN-formatted logon name; may change when organizations rename or restructure.
- `objectGUID`: object identifier typically useful for internal correlation across the object's lifecycle.
- `objectSid`: SID bound to a security principal for domain access control.
- `manager`, `department`, `title`, `employeeID`: attributes that may be synced from HR or IAM if policy specifies.
- `memberOf`: reflects certain direct group links; does not replace computing full effective permissions from nested groups and other mechanisms.
- `userAccountControl`: bitmask flags describing certain account attributes/states; must be manipulated using proper bits and supported mechanisms.

**Authoritative data sources differ by attribute.** For example, HRIS may be the primary source for start/end dates, department, and manager, whereas AD stores accounts/memberships for authentication. If HR attributes are edited manually in AD while a connector continuously re-syncs, edits may be overwritten and drift will reappear.

### An OU Is Not a Role

**OUs** organize objects and aid GPO/admin delegation. **Security groups** are typically the mechanism used as inputs to ACLs and group-based permissions. Do not assume that moving a user to the `Finance` OU automatically updates their finance roles across all applications.

### Nested Groups and Effective Permissions

A user may belong to Group A; A is nested in Group B; B holds permissions on a resource. During reconciliation, **reading only direct groups** can miss inherited rights. Additionally, permissions may be granted directly to a SID, via ACLs, via local machine groups, or via application-specific mechanisms.

## 5. Active Directory in the Overall IAM Architecture

```mermaid
flowchart TD
    H[HRIS / contracts / relationship source] --> I[IAM / IGA computes target state and permissions]
    I --> A[AD DS: users, groups, computers]
    I --> P[IdP / SSO / MFA]
    A --> P
    I --> C[SCIM / connectors]
    C --> S[SaaS apps and target systems]
    A --> L[On-premises resources / LDAP / Kerberos]
    P --> S
    S --> R[Reconciliation, audit, and access control]
    L --> R
    R --> I
```

This diagram illustrates **possible integration patterns**, not that every organization uses the exact same sync direction. Some organizations sync a subset of identities from AD to a cloud IdP; others actively govern permissions in IGA and push changes to both AD and applications.

**AD is not the SCIM protocol.** One application may pull users from AD through a connector, while another SaaS app receives accounts via SCIM. Clearly establish which system creates accounts, which authenticates, and which enforces entitlements.

## 6. Joiner: Account Creation and Initial Access Provisioning

An illustrative Joiner workflow:

1. HR confirms the new employee has completed appropriate identity proofing, along with employee ID and effective date.
2. IAM creates the internal identity and computes the **desired state** per policy.
3. The connector creates the user in AD with a stable identifier, required attributes, and appropriate OU.
4. The account may be pre-staged, but is only **activated at the permitted time**.
5. The system assigns baseline security groups based on **RBAC**; sensitive rights go through approvals.
6. The employee enrolls authenticators/MFA at the IdP or delegated system.
7. Required accounts and groups are synced to SaaS/applications via SCIM or connectors.
8. IAM reconciles AD and target systems, verifying **right permissions, not granted early**.

For example, Lan joins the support department. HR confirms `employeeID=EMP-2077` and the start date. IAM creates the AD account and assigns company directory and support groups. Full CRM export rights should not be granted just because Lan sits in the support OU; separate approval and scope per policy are required.

**Initial password setting** or MFA enrollment must follow a secure enrollment workflow. Never send plaintext passwords over unprotected email or store secrets in tickets.

## 7. Mover: Department Transfers and Removing Old Permissions

The goal of Mover is not merely editing the `department` attribute. The workflow must **recalculate desired permissions**, perform a comparison, and revoke permissions that no longer have a valid basis.

| Change | IAM/AD task | Verification point |
| --- | --- | --- |
| Change department/title/manager | Update attributes from authoritative source | Attributes in AD and apps match on effective date |
| Receive new role | Add appropriate groups and grant approved entitlements | User actually holds required permissions |
| Leave old role | Remove groups and direct grants no longer appropriate | No lingering old access via nested groups/ACLs |
| Change unit/tenant | Update scope and ABAC conditions | Cannot view data outside new scope |
| Change job sensitivity | Enforce MFA/step-up if required by policy | Assurance level matches new privileges |

For example, Ha transfers from Accounting to Data Analytics. HR confirms the Mover; IAM removes `ERP-Invoice-Approvers` and adds `Analytics-Readers`. Yet if ERP still holds a **local role** assigned directly to Ha, removing the AD group is insufficient. ERP must be reconciled to detect residual access.

Some applications or previously created sessions may **cache groups/roles or tickets**; therefore, evaluate when permission changes actually take effect. Never claim that removing an AD group instantly invalidates every app session and issued ticket.

## 8. Leaver: Disabling, Revoking Permissions, and Preserving Data

When employment or a contract ends, a key part of Leaver is **disabling sign-in capability** and **revoking permissions** across relevant systems.

| Target | Handling to consider | Limitations |
| --- | --- | --- |
| **AD user** | Disable account per authoritative event and timestamp | Does not automatically terminate sessions/tokens outside AD |
| **Security groups/ACLs** | Remove invalid memberships and direct permissions | Check nested groups and local ACLs |
| **IdP/SSO** | Block new logins, handle sessions/refresh tokens | App sessions may persist independently |
| **SaaS/app accounts** | Deprovision via SCIM/connector/API | AD disable does not guarantee app account deactivation |
| **Credentials** | Revoke or rotate related secrets, certificates, API keys | Shared technical accounts must be handled |
| **Data and resources** | Transfer ownership and retain per policy | Never arbitrarily delete business data |

**Disable differs from delete.** An account may need to retain its record, audit trail, and necessary references for a period before deletion. However, keeping a record does not mean keeping sign-in capability active.

For urgent Leaver cases, never use a temporary password-lockout triggered by failed logins in place of lifecycle disabling. Additionally, verify the departed user **retains no actual access** via app sessions, tokens, or standalone credentials.

## 9. AD, IdP, and SSO: Distinguishing Technical Boundaries

**AD DS** can serve as the underlying directory for domain authentication and an information source for another IdP. **SSO** is the experience of authenticating once to access multiple applications; OIDC/SAML may be operated by an IdP connected to AD or by another component.

Illustrative scenarios:

- **Internal Kerberos SSO:** domain-joined machines access internal services using appropriate Kerberos tickets.
- **Federated SSO:** SaaS applications accept OIDC tokens or SAML assertions from a configured trusted IdP.
- **Identity synchronization:** a connector transfers a set of accounts/attributes between AD and another platform.
- **Provisioning:** SCIM/APIs create, update, or disable accounts in target applications.

These mechanisms **are not identical**. When AD disables a user, existing OIDC sessions in other applications may remain active depending on design. When SCIM reports an account update succeeded, local ACLs or old access tokens still need verification.

## 10. RBAC, ABAC, and Active Directory Groups

**RBAC** (*Role-Based Access Control*) binds permissions to roles. AD security groups are commonly used as one way to represent roles or permission sets at the infrastructure layer. **ABAC** (*Attribute-Based Access Control*) also evaluates subject, resource, and context attributes to make access decisions.

Pseudocode example:

```text
ALLOW read_customer_ticket IF
    subject.lifecycle_status == "active"
    AND subject.has_effective_group("Support-Readers")
    AND subject.region == resource.region
    AND resource.classification IN subject.allowed_classifications
ELSE DENY
```

This is an illustrative policy, **not default AD syntax**. AD groups do not automatically enforce application-level region or classification conditions. APIs/applications require a **Policy Enforcement Point (PEP)** and trustworthy attribute data to check permissions.

**Do not equate AD groups with actual permissions in every SaaS app**: apps may use separate roles, local ACLs, or cached claims. Reconcile at the target system.

## 11. Service Accounts, Machine Accounts, and Privileged Access

AD stores not only employee accounts. It can store **service accounts**, computer accounts, and objects serving workloads. In appropriate Windows environments, **Group Managed Service Accounts (gMSA)** can manage service passwords better than manual static-password accounts, though workload compatibility must be checked.

Service account management processes should define:

1. Business/technical **owner** and the service using the account.
2. **Purpose, environment, and least-privilege permissions** of the account.
3. **Credential lifecycle:** mechanisms for storing, rotating, and revoking secrets.
4. **No interactive logon** if the workload does not need it and policy permits restriction.
5. **Dependencies:** applications, scheduled tasks, Windows services, and integrations using it.
6. **Offboarding:** transfer ownership when the responsible engineer leaves; revoke secrets when the workload retires.

Never immediately delete a service account simply because its creator became a Leaver. First check dependencies and transfer ownership, while removing the departed individual's access from admin tools, vaults, and deployment environments.

Privileged accounts and groups such as domain administration groups require strict controls: separating admin accounts from standard accounts where appropriate, enforcing MFA where supported, and managing privileged access (**PAM**) according to risk. Joining high-privilege groups is never part of a default Joiner workflow.

## 12. Operational Protection of Active Directory

An AD environment affects many applications; if a domain is compromised, the impact can spread widely. Measures to evaluate include:

| Risk | Consequence | Appropriate control |
| --- | --- | --- |
| Overly broad AD admin rights | Widespread unauthorized identity and permission changes | Least privilege, scoped delegation, PAM, periodic reviews |
| Service account abuse | Persistent access and privilege propagation | gMSA where suitable, secret rotation, owners, logon restrictions |
| Unprotected LDAP services | Credential exposure or stream tampering | TLS, binding/signing per supported config, client validation |
| Poor visibility into nested groups | Residual privileges after Mover | Reconcile effective memberships and ACLs |
| Broadly configured domain trusts | Shifted trust boundaries | Review trusts, segment, and limit scope |
| Broken identity sync | Orphaned accounts or attribute drift | Connector monitoring, safe retries, reconciliation |
| Shared admin accounts | Weak accountability | Individual admin identities, auditing, and access controls |
| Unverified Leaver | Residual sessions and entitlements | Disable, revoke, and read back at every target |

**Group Policy** can enforce many security configurations on domain-joined machines, yet does not replace SaaS application policies or token revocation. Additionally, protect DC backups, restoration workflows, admin delegation, system time synchronization, and privileged sync connections.

## 13. Account Reconciliation: Comparing AD with Target Systems

A reliable reconciliation workflow must compute **desired state** from workforce relationships, approvals, RBAC/ABAC, and time-bound exceptions; then read **observed state** from AD and each connected application.

```text
desired = valid permissions per identity, effective date, and policy
actual  = observed permissions in AD + target applications

missing = desired - actual
extra   = actual - desired
```

The model above describes logical comparison only. Normalize account IDs, nested groups, direct grants, application roles, and timing conditions. **Never auto-delete every discrepancy** when approved exceptions or unowned technical accounts may exist; investigate root source and risk level properly.

For instance, a departed employee is removed from AD's `Finance` group, yet their ERP account remains active. Inspecting only AD might report completion; **actual access inside ERP** is the required evidence.

## 14. Operational Scenarios

### Scenario A — Joiner Has an Account but Lacks Permissions

IT created an AD account for Minh, yet Minh cannot access the team folder. Check effective date, provisioning policies, security groups, resource ACLs, sync status, and when membership updates take effect. Never fix this by adding Minh to a broad admin group.

### Scenario B — Mover Retains Accounting Permissions

Ha transfers to Analytics. The `department` attribute updated in AD, yet Ha remains in the accounting group because the workflow failed to revoke it. Determine desired state, remove invalid memberships, check nested groups and ERP entitlements, and read back actual permissions.

### Scenario C — Leaver Still Uses SaaS

The AD-connected IdP blocked new logins, yet a previously established CRM session remains alive. Locking AD is insufficient; coordinate session/token revocation and SaaS deprovisioning via appropriate mechanisms, and verify access is denied.

### Scenario D — Service Account Loses Its Owner

A service account running backup jobs lacks an owner because the engineer who created it left. Do not delete blindly. Verify the workload, assign a new owner, evaluate credentials/permissions, rotate at-risk secrets, and plan replacement if appropriate.

## 15. Auditing and Evaluation Metrics

AD and related systems must log account, group, and privilege changes, notable authentication events, policy edits, and provisioning/deprovisioning results. Audit trails must tie to **stable identity, JML event source, executing person or process, timestamp, target system, and verification result**.

Useful metrics:

- **Joiner provisioning latency:** time from effective event until target permissions are properly granted.
- **Mover excess entitlement count:** number of stale groups/permissions lingering after role transfer.
- **Leaver time to revoke:** time until accounts and permissions across targets actually lose validity.
- **Orphaned account rate:** percentage of accounts lacking a valid identity or owner.
- **Privileged group membership drift:** unapproved changes to privileged groups.
- **Directory-to-app reconciliation coverage:** reconciliation coverage between AD and SaaS/apps.
- **Service account ownership coverage:** proportion of technical accounts with clear owners and lifecycles.

Never log plaintext passwords, Kerberos tickets, access tokens, API keys, or raw private keys in ordinary logs. Identity data must be access-controlled, retained, and purged according to policy.

## 16. Self-Check Questions

**Scenario 1:** A user is moved to a new OU. Are all application permissions guaranteed to change to the new department? **No.** An OU is not a role; check groups, ACLs, and target entitlements.

**Scenario 2:** A Leaver account is disabled in AD. Can all SaaS sessions be assumed invalidated? **No.** Revoke and reconcile at the IdP/applications.

**Scenario 3:** Two accounts share the same login name across different periods. Are they definitely the same AD object? **No.** Check stable identifiers and object lifecycle, not just the name.

**Scenario 4:** An application requires regional permissions. Are AD security groups alone sufficient for every case? **Not by default.** Design RBAC/ABAC and enforcement using trustworthy attributes.

**Scenario 5:** An engineer leaves while a production job's service account continues running. Should the account be deleted immediately? **No.** Verify dependencies, transfer ownership, minimize permissions, and manage credentials.

## Key Takeaways

**Active Directory Domain Services** is a key directory, account, group, and authentication foundation in enterprise Windows environments; however, **AD does not replace the entire IAM system**. Within **Joiner–Mover–Leaver**, organizations must coordinate HR sources, **AD DS, IdP/SSO, SCIM/connectors, RBAC/ABAC, service accounts, and auditing** to create accounts on time, adjust and revoke permissions within proper scope, and **reconcile at target systems** to detect and eliminate residual access.
