# Group Directory in IAM Identity Lifecycle Management

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what a **Group directory** is, the role of groups in a directory service, and distinguish **group**, **group membership**, **role**, **entitlement**, and **account**.
2. Describe how groups are represented in **LDAP**, **Active Directory (AD)**, and **cloud identity directories/IdPs**, including identifiers, attributes, members, nested structures, and dynamic groups.
3. Read examples of **LDAP DN, LDIF, and LDAP search**, and understand the differences among `member`, `memberOf`, `uniqueMember`, `memberUid`, and SCIM `Group.members`.
4. Design group assignment policies based on HR sources, the **Joiner–Mover–Leaver (JML)** identity lifecycle, birthright groups, RBAC/ABAC, least privilege, and Separation of Duties (SoD).
5. Analyze effective permissions produced by **nested groups**, group-to-role mappings, SSO claims, SCIM synchronization, and app-local roles.
6. Reconcile **desired membership** against **actual membership**, handling group renames/moves, replication delays, connector failures, out-of-band memberships, and orphaned accounts.
7. Establish ownership, reviews, auditing, and revocation mechanisms to prevent **privilege accumulation** and **residual access** in an IAM ecosystem.

## 1. What Is a Group Directory?

A **directory service** stores and queries organization-managed objects such as users, accounts, computers, groups, devices, or certain service objects. In an IAM architecture, the **Group directory** is the modeling and operational part managing **groups and membership relationships** within a directory service.

A group may represent:

- A set of users meeting a common condition, such as active employees.
- A set of accounts needing assignment to an application or permission to use a resource.
- A business or technical role mapped to entitlements.
- A distribution list for notifications, **not necessarily carrying security permissions**.
- A parent group aggregating child groups, when the platform supports **nested membership**.

For example, an employee belongs to `GRP-EMPLOYEE-ACTIVE` and `GRP-HR-PORTAL-USERS`. The first group may classify workforce status; the second is linked by IAM to permission to open the HR portal application.

**A group's name does not prove the group is safe.** A group named "staff" mapped to a sensitive application could grant very broad permissions. Proper control requires knowing **which group, which members, what membership source, what permissions it maps to, and until when it is valid**.

### 1.1. Group, Identity, Account, and Entitlement Are Different Layers

| Concept | Meaning in IAM | Illustrative example |
|---|---|---|
| **Identity** | Governed entity across multiple systems | `identityId=IDN-2401` |
| **Directory account** | Principal record in the directory | `uid=lan,ou=people,dc=example,dc=org` |
| **Group object** | Object holding identifier, type, policy, and membership relationships | `cn=hr-portal-users,ou=groups,dc=example,dc=org` |
| **Membership** | Relationship where an account or group belongs to another group | Lan is a member of `hr-portal-users` |
| **Role** | Set of responsibilities/permissions under RBAC | `EmployeeSelfServiceReader` |
| **Entitlement** | Specific permission in an application/resource | `hr.profile.read_own` |
| **Effective permission** | Resulting permission after evaluating groups, roles, rules, and context | Allowed to read own HR profile |
| **Birthright access** | Baseline permissions automatically granted when eligible | Reading the employee handbook |

Not every directory decides authorization directly. A directory may simply be the source **identifying accounts and groups**; the IdP, gateway, or application applies mappings to grant actual access.

### 1.2. Benefits of Centralized Group Management

Group management reduces the need to assign individual permissions to thousands of people. When policy changes, IAM can update group membership or group mappings rather than editing every account.

However, the more groups are used as an authorization mechanism, the larger the **blast radius** of a mistake: adding an account to the wrong group or adding a new permission to a broad group can affect many systems at once. Therefore, a group directory requires **owners, policies, auditing, and reconciliation**.

## 2. Where Does the Group Directory Sit in an IAM Architecture?

An enterprise system may use an LDAP directory, Microsoft Active Directory, a cloud IdP, and multiple applications with local groups. They do not always share the same data store or identifiers.

```mermaid
flowchart TD
    HR["HRIS / HR Source<br/>workerType, department, status"]
    IAM["IAM / IGA<br/>desired groups, policy, approval"]
    DIR["Directory service<br/>LDAP / AD / Cloud directory"]
    IDP["IdP / SSO<br/>authentication, group claims"]
    SCIM["SCIM / Provisioning connector"]
    APP["SaaS apps / App-local groups"]
    AUD["Audit / Reconciliation"]
    HR --> IAM
    IAM -->|"Provision / deprovision"| DIR
    DIR --> IDP
    IAM --> SCIM
    SCIM --> APP
    IDP -->|"SAML/OIDC assertions / tokens"| APP
    DIR --> AUD
    APP --> AUD
    IAM --> AUD
```

This diagram is only an illustrative model. Some organizations use **AD as the primary group source** and sync up to a cloud IdP; others use a cloud directory directly as the source; others allow applications to maintain their own groups.

For each group, you must clearly define:

1. **Source of truth**: who holds authority over its existence and membership?
2. **Execution point**: in which directory is membership written?
3. **Synchronization path**: does data flow via directory sync, connectors, SCIM, or SSO claims?
4. **Authorization point**: who enforces permissions on real requests?
5. **Reconciliation point**: which systems are read back to prove the outcome?

If HR updates a department successfully, but the directory or application retains the old group, residual access can still persist.

## 3. Groups in an LDAP Directory

**LDAP (Lightweight Directory Access Protocol)** provides a way to query and modify directory records according to a schema. A record has a **Distinguished Name (DN)** and a set of attributes. The DN identifies the named location in the directory tree; this name can change if the object is renamed or moved.

### 3.1. `groupOfNames` Groups

A familiar LDAP group type is the `groupOfNames` object class, containing the `member` attribute pointing to member DNs.

LDIF example:

```ldif
dn: cn=hr-portal-users,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: hr-portal-users
member: uid=lan,ou=people,dc=example,dc=org
member: uid=an,ou=people,dc=example,dc=org
description: Users eligible for the HR portal
```

This is a **test directory** example, not real data. Under standard `groupOfNames` schemas, `member` is a required attribute; the ability to create a completely empty group depends on the object class/directory strategy and should not be assumed uniform across servers.

### 3.2. Other Membership Types

| Object class/attribute | Reference type | Key takeaways |
|---|---|---|
| `groupOfNames` / `member` | DN of user or schema-allowed object | The group holds DN references |
| `groupOfUniqueNames` / `uniqueMember` | DN, optionally with a unique identifier per schema | Differs from the `member` attribute name |
| `posixGroup` / `memberUid` | UID/member name string per POSIX schema | Not DNs by default |
| `memberOf` | Reverse-relationship attribute if implemented by the directory | Not automatically provided by every LDAP server |
| AD `group` / `member` | List of member DNs | Has AD-specific semantics, including scope/type |
| SCIM `Group.members` | Member resource ID at the SCIM target | Never copy raw LDAP DNs as IDs without mapping |

**Do not assume every LDAP group automatically updates `memberOf`.** Some systems use backlinks or plugins, while others require searching for groups containing the user's DN. In Active Directory, `memberOf` also has notable exceptions such as **primary group**.

### 3.3. Querying Groups and Members

Example LDAP query for a group by CN:

```bash
ldapsearch -LLL -x -H ldaps://ldap.example.org \
  -b "ou=groups,dc=example,dc=org" \
  "(cn=hr-portal-users)" dn cn member description
```

Example finding groups containing a specific member DN:

```bash
ldapsearch -LLL -x -H ldaps://ldap.example.org \
  -b "ou=groups,dc=example,dc=org" \
  "(member=uid=lan,ou=people,dc=example,dc=org)" dn cn
```

These are **illustrative commands to understand structure**, not for production use without verifying endpoints, query permissions, schema, TLS, and actual authentication configurations. Real environments should use **protected binds, scoped permissions, and secret management**, never passing passwords on the command line or in logs.

If building filters dynamically from user input, **escape according to LDAP filter rules** rather than concatenating raw strings. DN escaping and LDAP filter escaping are **two different operations**.

### 3.4. DN, CN, and Stable IDs

A group may change its `cn` or move between OUs, causing its DN to change. In some systems, objects have more durable identifiers:

- **AD `objectGUID`** is typically stable for an object across its lifecycle.
- Some LDAP servers provide **`entryUUID`** or a vendor-specific attribute.
- Cloud directories may provide a platform-issued **object ID**.
- SCIM Groups have their own **`id`** at the target service provider.

Mappings should keep an **internal canonical ID + the real ID in each system**. Do not rely solely on `displayName` or `cn` to identify groups to grant or remove in multi-tenant, multi-directory environments.

## 4. Groups in Active Directory

**Microsoft Active Directory Domain Services (AD DS)** stores groups as directory objects with types, scopes, and attributes such as `member`, `memberOf`, `groupType`, and specific identifiers.

### 4.1. Security Groups vs. Distribution Groups

| Type | Typical purpose | IAM notes |
|---|---|---|
| **Security group** | Used in access control lists, delegation, and related mechanisms | Membership can directly impact permissions |
| **Distribution group** | Information distribution lists, e.g., email | Should not treat every distribution group as a security entitlement |
| **Cloud IdP group** | App assignment, conditional access, classification, or authorization | Semantics depend on platform and mapping |
| **Application group** | Local roles/permissions within a SaaS or application | May not map one-to-one with AD groups |

Do not grant sensitive permissions based on **names that merely sound like security groups**. Verify the object type and its actual relationship with ACLs, roles, or app assignments.

### 4.2. Group Scopes in AD DS

AD DS supports common scopes:

- **Global group**: typically used to collect principals within a suitable domain scope, then grant permissions via other groups.
- **Domain local group**: typically used to assign permissions to resources within the corresponding domain per AD rules.
- **Universal group**: used when broader scope across a forest is needed, subject to topology and allowed members.

Rules governing **who can be a member, which groups can nest inside which groups, and which resources are in scope** depend on domain/forest functional levels and specific AD constraints. When building real policies, consult product documentation and forest configuration; scope cannot be inferred solely from a prefix in the group name.

### 4.3. Direct Membership, Nested Membership, and Primary Group

In AD, when a user is added to a group, the group's `member` attribute links to the user; the user's `memberOf` attribute typically reflects **direct memberships**, rather than automatically returning the entire chain of nested groups.

Two important cases:

1. **Nested group**: user belongs to Group A, Group A belongs to Group B; Group B's permissions may take effect depending on the application and group scope.
2. **Primary group**: AD's primary group mechanism is not represented as normal membership via `memberOf`. Thus, listing only `memberOf` may be **incomplete** when evaluating all relevant groups.

Do not derive effective permissions from a single `memberOf` query while ignoring nested groups, group scope, primary group, local groups, and how applications process groups.

### 4.4. Groups and Logon Tokens

In certain AD/Kerberos/Windows environments, group/authorization information may be embedded into a **logon token** or identity data used for authentication/authorization. If a user is removed from a group in the directory while retaining an existing logon session, permissions observed in that session may not change immediately.

This is an example of **stale authorization**. Mitigations may include requiring re-authentication, refreshing tickets/tokens, or performing live permission checks per system. **Updated directory membership does not prove all sessions lose permissions immediately.**

## 5. Cloud Directory, IdP Groups, and SCIM Groups

A cloud identity directory or IdP may manage groups used for application assignment, conditional access, SaaS access, or identity classification. Data may be synced from on-prem AD/LDAP or created directly in the cloud.

### 5.1. Deciding Who Owns Membership

For example, an enterprise has these groups:

- `GRP-STAFF-ACTIVE`: managed by HR/IAM policy, based on valid workforce relationships.
- `GRP-PROJECT-A`: managed by project managers/business approvers.
- `GRP-CLOUD-ADMIN-JIT`: managed by PAM/JIT policy.
- `GRP-APP-CRM-USERS`: provisioned to the CRM application via a connector.

A manual operation in the cloud IdP should not overwrite HR/IGA-sourced membership without authoritative approval. Conversely, do not automatically delete a group owned by a project workflow simply because it is absent from HR's birthright group list.

### 5.2. A SCIM Group Is a Resource in the Target System

**SCIM 2.0** defines `User` and `Group` resource models for provisioning. A Group may include `members` referencing resources within the **SCIM service provider**.

Abbreviated Group resource example:

```json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:Group"
  ],
  "id": "scim-group-401",
  "displayName": "hr-portal-users",
  "members": [
    {
      "value": "scim-user-2401",
      "type": "User",
      "display": "Lan"
    }
  ]
}
```

In this example:

- The Group's `id` is defined by the target SCIM system.
- `members[].value` references the **User/Group resource ID on the target SCIM server**, not an LDAP DN or HR personId.
- `displayName` is a display name, not a stable key for synchronization.
- Group membership can be managed via `PATCH`, though each service provider's capabilities must be verified.

### 5.3. Updating Membership via SCIM Example

Request to add a user to a SCIM Group when the target supports `PATCH`:

```http
PATCH /scim/v2/Groups/scim-group-401
Authorization: Bearer <redacted>
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "add",
      "path": "members",
      "value": [
        { "value": "scim-user-2401" }
      ]
    }
  ]
}
```

After sending, the connector must check the response and **GET the Group or an equivalent permission API** to verify state. HTTP 2xx at the provisioning layer does not always mean application permissions have taken effect. Some apps retain local roles, custom mappings, or asynchronous sync.

### 5.4. SSO Claims Differ from Provisioning Groups

| Mechanism | Transport | Timing | What to verify |
|---|---|---|---|
| **SAML group attribute/claim** | Assertion issued by IdP to SP | During SSO transaction | Which claims the SP receives, and whether truncated/capped |
| **OIDC group claim** | ID token/userinfo/appropriate claim per config | Per flow and claim issuance mechanism | Trusted claim source, audience, and data age |
| **SCIM Group provisioning** | User/Group management API at target | On sync or event | Whether actual app group/membership matches |
| **App-local role** | App's database or policy | Runtime/separate sync | True effective authorization |
| **Directory group** | LDAP/AD/cloud directory | On query or sync | Direct/indirect membership and freshness |

**SSO is federated authentication; SCIM is account/group provisioning; the directory stores/serves objects; and the application enforces permissions.** These layers relate to one another but do not replace one another.

## 6. Direct Membership, Nested Membership, and Effective Permissions

### 6.1. Nested Groups

In many directories, one group can be a member of another group:

```mermaid
flowchart LR
    U["Lan / Directory account"]
    A["Group: sales-team"]
    B["Group: commercial-staff"]
    C["Group: crm-readers"]
    R["CRM role: CustomerRead"]
    U --> A
    A --> B
    B --> C
    C --> R
```

Lan does not necessarily have direct membership in `crm-readers`, yet CRM access **may** arise through the nested chain if the directory, IdP, and CRM all support and map it that way.

Check:

- How many levels of nesting exist?
- Does group scope permit that chain?
- Which component evaluates transitive membership?
- Are there group cycles?
- Does an app actually expand nested groups or read only direct members?
- Can **effective permissions** be evaluated rather than merely checking group names?

Do not conclude an application always supports nested groups just because AD/LDAP allows that structure.

### 6.2. Graph Traversal Algorithm for Membership

Groups can be modeled as a directed graph. A BFS/DFS needs a `visited` set to prevent loops and bound resources:

```text
function resolveEffectiveGroups(principal, directory):
    pending = getDirectGroups(principal)
    visited = emptySet()

    while pending is not empty:
        group = pending.pop()

        if group in visited:
            continue

        visited.add(group)

        parents = directory.getParentGroups(group)
        for parent in parents:
            if parent not in visited:
                pending.push(parent)

    return visited
```

This pseudocode illustrates computing **group ancestor closure**, not a universal algorithm applying verbatim to all AD/LDAP deployments. Real implementations must account for group scopes, primary groups, cross-domain links, dynamic rules, read permissions, and cycle/depth limits, while ensuring malformed directory data cannot cause DoS.

### 6.3. Out-of-Band Groups and Unintended Inherited Permissions

Suppose `employees-active` is a baseline group driven by HR. Later, an administrator accidentally adds `employees-active` into the `finance-exporters` group. A new employee could receive data export privileges without ever receiving business approval.

Therefore, monitor **both user membership changes** and **group-to-group/group-to-role relationship changes**. Inherited permissions can appear without modifying individual users.

## 7. Static Groups, Dynamic Groups, and Eligibility Criteria

### 7.1. Static Groups

A **static group** contains memberships added or removed directly by an admin, IAM workflow, or connector. The group does not have to be maintained manually; a policy engine can automatically orchestrate updates to a static group.

Pros: membership is controllable via API, easy to tie to approvals and audits. Cons: if events are lost or connectors fail, membership can go stale and require reconciliation.

### 7.2. Dynamic Groups

A **dynamic group** determines members from attribute conditions, such as active account, worker type, department, or location. The platform's engine computes membership according to its own rules and evaluation cadence.

Illustrative logic example:

```text
eligibleForEmployeeGroup(identity, hr, now) =
    identity.proofingStatus == VERIFIED
    AND hr.workerType == EMPLOYEE
    AND hr.employmentStatus == ACTIVE
    AND now >= hr.effectiveStart
    AND (hr.effectiveEnd is null OR now < hr.effectiveEnd)
```

The condition above is **pseudocode**, not AD, LDAP, or cloud IdP syntax. Dynamic group support and available attributes depend on the product.

**Never treat user-editable attributes as trusted authorization sources.** If a finance group relies on `department`, that attribute must sync from the HR source of truth or an approved source.

### 7.3. Birthright vs. Business Roles vs. Privileged Access

| Group | Audience | Policy |
|---|---|---|
| **Birthright** | People with valid HR relationships needing baseline access | Automatic when eligible; revoked when eligibility ends |
| **Department group** | People in an HR-confirmed unit | Can be automated, but must constrain business privileges |
| **Application role group** | People needing a specific function | Tied to role/job function and owner/approval |
| **Privileged/PAM group** | People delegated sensitive admin rights | Strong MFA, JIT, time-bound, SoD, and audit |
| **Project group** | Temporary project participants | Sponsor/owner, purpose, expiry, and review |
| **Workload group** | Service principals or dedicated devices | Dedicated lifecycle and permissions for non-human identities |

Belonging to Department Finance **does not automatically** grant payment approval rights. A department group can help scope access, but sensitive entitlements still require roles, SoD, approvals, and additional checks.

## 8. Group Directory in Joiner–Mover–Leaver

### 8.1. Joiner: Assigning Baseline Groups Under Proper Conditions

When a new person joins, HRIS sends a trusted event; IAM creates/links the identity to an account and evaluates which groups are required.

```mermaid
sequenceDiagram
    participant HR as HRIS
    participant IAM as IAM / IGA
    participant DIR as Directory
    participant IDP as IdP / SSO
    participant APP as App / SCIM
    participant AUD as Audit

    HR->>IAM: Joiner + personId + role + effectiveAt
    IAM->>IAM: Proofing, account correlation, eligibility
    IAM->>DIR: Create/link account and assign valid groups
    DIR-->>IAM: Directory result
    IAM->>IDP: Sync groups or update entitlements
    IAM->>APP: SCIM/connector when needed
    APP-->>IAM: Provisioning result
    IAM->>DIR: Read back direct/effective membership
    IAM->>APP: Read back target account/role
    IAM->>AUD: Record policy version, decision, and state
```

For example, user Lan is a verified active employee:

- Eligible for `employees-active`.
- Eligible for `employee-self-service`.
- May need `crm-readers` if assigned the corresponding duty.
- **Not** automatically added to `domain-admins` simply because the account was created in the same directory.

If the start date is still in the future, IAM may pre-provision the account while holding access in a pending state; **account presence in the directory does not mean immediate access is allowed**.

### 8.2. Mover: Recalculating Membership and Associated Permissions

When Lan transfers from Sales to Finance, old permissions must be re-evaluated.

```text
Before Mover:
    employees-active
    sales-team
    crm-readers

After Mover, per illustrative policy:
    employees-active
    finance-team
    expense-readers

To remove when no longer valid:
    sales-team
    crm-readers
```

Only adding new groups while keeping old ones causes **privilege accumulation**. However, one must also avoid blindly deleting groups owned by other workflows. You must track the **source/owner of each membership**, approved exceptions, validity periods, and groups granted by separate projects.

### 8.3. Leaver: Block Access, Remove Groups, Reconcile

When HR/contractor sources confirm an effective Leaver:

1. Disable the account/SSO per policy.
2. Remove memberships and entitlements that are no longer valid in the directory and applications.
3. Revoke local accounts, API keys, sessions, tokens, credentials, and independent login paths where applicable.
4. Handle privileged groups, nested groups, and direct permissions.
5. Read back directory/app state, accounting for replication delays and stale caches.
6. Retain audit/records per retention policy; do not re-enable merely because the account record still exists.

**Removing from a group is not equivalent to complete deprovisioning.** A Leaver may still hold a local account or directory-independent tokens.

### 8.4. Rehire: Do Not Restore the Old Snapshot Verbatim

When a former worker returns, IAM must verify identity/account correlation, proofing, and the new HR relationship. An old group might retain no-longer-valid permissions, so prior memberships must not be automatically reused.

Recalculate **desired groups under current policy**, handle legacy credentials/sessions, and read back effective entitlements after activation per workflow.

## 9. Group Directory and RBAC/ABAC

### 9.1. RBAC: From Group to Role

A directory group can serve as input to assign a role:

```text
Directory Group: grp-hr-self-service
    → IdP / App mapping: EmployeeProfileReader
    → Application permission: employee.profile.read_own
```

Good policy keeps clear **group-to-role boundaries**, and mapping updates must be reviewed like security permission changes, not merely as group name edits.

### 9.2. ABAC: Groups Alone Are Insufficient for All Decisions

For example, an HR application needs to let employees view **their own** profile, without viewing others' profiles just for being in the same group:

```text
ALLOW(subject, action, resource) WHEN
    subject.lifecycleState == ACTIVE
    AND subject.accountState == ENABLED
    AND subject.groups CONTAINS "grp-hr-self-service"
    AND action == "employee.profile.read"
    AND resource.ownerIdentityId == subject.identityId
    AND request.context.meetsSecurityPolicy
```

This is pseudocode. **Group membership is one attribute in the authorization decision**, while ABAC constrains by resource, environment, time, and other conditions.

### 9.3. Separation of Duties (SoD)

If the groups `expense-requesters` and `expense-approvers` allow the same person to submit and approve their own expenses, an SoD conflict arises. Depending on business workflows, policy must detect and block or control exceptions.

Thus, one must evaluate **effective roles across both nested groups and direct grants**, not just two group names shown in an admin UI.

## 10. Group Catalog and Ownership

A group needs governance metadata stored separately from the directory object if the platform does not retain enough detail.

Illustrative catalog record example:

```json
{
  "canonicalGroupId": "GRP-HR-PORTAL-USERS",
  "displayName": "hr-portal-users",
  "groupPurpose": "ACCESS_TO_HR_PORTAL",
  "groupCategory": "APPLICATION_ROLE",
  "directorySystem": "CORPORATE_LDAP",
  "directoryObjectId": "directory-group-0019",
  "targetMappings": [
    {
      "targetSystem": "HR_PORTAL",
      "targetGroupId": "scim-group-401",
      "role": "EmployeeProfileReader"
    }
  ],
  "eligibilityPolicyId": "hr-portal-v4",
  "groupOwner": "HR-APPLICATION-OWNER",
  "technicalOwner": "IDENTITY-PLATFORM",
  "approvalRequired": false,
  "reviewIntervalDays": 90,
  "lifecycleState": "ACTIVE"
}
```

This schema is not an LDAP/SCIM standard. Each group should have:

- A **business owner** explaining its purpose and eligible audience.
- A **technical owner** operating the directory/connector.
- A **membership source**: HR rule, IGA request, PAM, or manual administration.
- **Permission mapping paths** and sensitivity level.
- **Effective/expiry dates** for temporary groups.
- **Access review cadence**, approvals, and SoD rules.
- **Group state**: active, being replaced, retired.
- **Stable identifiers** in each directory/application.

Do not leave ownerless groups with unknown permission grants widely active in the system.

## 11. Safe Group and Membership Provisioning

### 11.1. Management Actions

A directory management system typically needs to:

- Create groups with clear IDs, types, scopes, owners, and metadata.
- Rename/update group descriptions while preserving mappings.
- Add/remove direct members per policy.
- Manage nested groups with cycle/scope controls.
- Sync groups to the IdP/applications.
- Mark groups deprecated/retired and remove permission mappings cleanly.
- Audit which person or workflow modified membership.

**Do not treat group changes as harmless.** Adding one group into a privileged group can grant permissions to every member of the child group.

### 11.2. LDAP Membership Modification Example

LDIF example showing adding a DN to a test group:

```ldif
dn: cn=hr-portal-users,ou=groups,dc=example,dc=org
changetype: modify
add: member
member: uid=binh,ou=people,dc=example,dc=org
```

Example removing a member:

```ldif
dn: cn=hr-portal-users,ou=groups,dc=example,dc=org
changetype: modify
delete: member
member: uid=binh,ou=people,dc=example,dc=org
```

Do not execute these operations in production without verifying the exact DN, owner, policy, connector permissions, and effective state. In other systems, changes may happen via API/PowerShell/SCIM or dynamic rules rather than LDIF.

### 11.3. Idempotency and Pre-Write State Checks

If a Joiner event is processed multiple times, the system must not create duplicate same-named groups or repeatedly fail adding the same member. Workflows should rely on **desired vs. actual** state and stable identifiers:

```text
desired = evaluateAuthorizedMembership(identity, groupPolicy)
actual = readDirectMembership(groupId, directory)

if desired == MEMBER and actual == NOT_MEMBER:
    addMember(groupId, targetAccountId)

if desired == NOT_MEMBER and actual == MEMBER:
    removeMember(groupId, targetAccountId)

readBackDirectoryMembership()
reconcileTargetApplicationEntitlement()
```

This pseudocode omits exception handling to clarify logic. Before removing a member, verify that this workflow **owns that membership**. When source data is ambiguous or missing, do not automatically delete valid permissions managed by another workflow.

## 12. Synchronization, Replication, Caching, and Consistency

A directory service does not necessarily reflect every change instantaneously across all nodes, domains, and applications.

### 12.1. Common Sources of Latency

- **AD replication:** changes on one domain controller must replicate according to topology and schedule.
- **LDAP replication:** replicas may lag or temporarily disconnect.
- **Hybrid sync:** AD groups are synced to a cloud IdP on a schedule or event basis.
- **SCIM provisioning:** connectors may queue updates and applications may process them asynchronously.
- **Token/session caches:** group claims or roles already embedded in SAML/OIDC tokens or app sessions.
- **Authorization caches:** applications or gateways maintain their own cached permission lists.
- **Dynamic group evaluation:** rules require time to recalculate membership.

These latencies affect **both granting new access (Joiner)** and **revoking old access (Mover/Leaver)**. SLAs should be defined according to risk and system.

### 12.2. Delayed Mover Event Example

```text
09:00  HR updates Lan from Sales to Finance.
09:01  IAM computes new desired groups.
09:02  Primary LDAP/AD removes sales-team.
09:03  A replica still returns Lan in sales-team.
09:05  Cloud IdP receives the change.
09:07  Application still holds old token with sales-reader.
09:08  Reconciliation detects stale authorization.
09:10  App session/token is handled per policy.
```

Timestamps are illustrative only. **Do not treat step 09:02 as access revoked everywhere.** For sensitive roles, revocation or runtime policy checks are needed to shrink the residual window.

### 12.3. "Written Successfully" Differs from "In Effect"

Distinguish between:

| State | Meaning |
|---|---|
| `REQUESTED` | IAM sent the request |
| `APPLIED_TO_DIRECTORY` | Directory accepted the change |
| `REPLICATED_OR_SYNCED` | In-scope nodes/IdP confirmed updated |
| `APPLIED_TO_TARGET` | App/SCIM connector processed membership |
| `EFFECTIVE_ACCESS_VERIFIED` | Actual permissions at target app match policy |
| `RETRYABLE_ERROR` | Transient error needing retry |
| `REVIEW_REQUIRED` | Ambiguous mapping/owner/policy |
| `EXCEPTION_OPEN` | Incomplete within SLA, assigned an owner to mitigate risk |

These are **illustrative workflow states**, not standard LDAP or SCIM attributes.

## 13. Group Reconciliation: Comparing Desired vs. Actual

One of IAM's most critical tasks is periodically comparing policy-defined membership against actual membership in directories and applications.

### 13.1. What Must Be Reconciled

1. **Does the group exist in the expected directory?**
2. **Does the group have the correct type, scope, owner, and status?**
3. **Does the group have the right direct members?**
4. **Do nested groups produce unintended effective members?**
5. **Was any group-to-role mapping altered without review?**
6. **Does IdP/SCIM sync maintain matching IDs and statuses?**
7. **Do Leavers or role-changers still hold old permissions?**
8. **Do manual memberships have owners, justifications, and expirations?**
9. **Were any service accounts placed into human groups against policy?**
10. **Are there ownerless or unused groups still active?**

### 13.2. Classifying Discrepancies

| Discrepancy | Meaning | Appropriate action |
|---|---|---|
| **MISSING_GROUP** | Group required by policy does not exist at target | Verify mapping and provisioning |
| **MISSING_MEMBERSHIP** | Eligible user is not yet assigned | Reprovision per policy once mapping is certain |
| **EXCESS_MEMBERSHIP** | Ineligible account remains in group | Investigate, revoke, and assess residual access |
| **UNLINKED_GROUP** | Group exists at target without catalog mapping | Review owner; do not auto-create duplicate groups |
| **ORPHAN_GROUP** | Group lacks valid owner/need | Assess impact before retiring |
| **WRONG_GROUP_TYPE** | Distribution/security or scope mismatch for purpose | Approved change and permission check |
| **NESTED_PRIVILEGE_DRIFT** | Broad access via group-to-group nesting | Analyze graph; sever anomalous permission paths |
| **TARGET_MAPPING_DRIFT** | App role mapping differs from approved catalog | Fix mapping and read back |
| **STALE_SYNC** | Directory and application out of sync | Monitor SLA and retry |
| **INVENTORY_UNKNOWN** | Incomplete read due to API failure, missing permissions, or partial paging | Fix collector; do not falsely conclude membership errors |

**Never treat an API failing to return a member as proof of successful removal** if the query lacked permissions, did not finish pagination, or hit a stale replica.

### 13.3. Safe Reconciliation Pseudocode

```text
function reconcileManagedGroup(groupId, now):
    policy = loadApprovedGroupPolicy(groupId)
    snapshot = readDirectoryGroupSnapshot(groupId)

    if not snapshot.complete or snapshot.wrongTenant:
        return OPEN_COLLECTOR_EXCEPTION

    desired = evaluateMembershipFromAuthoritativeSources(policy, now)
    actual = snapshot.directMembers

    for principal in union(desired, actual):
        if correlationIsAmbiguous(principal):
            openManualReview(principal)
            continue

        if principal in desired and principal not in actual:
            planAuthorizedAdd(principal, groupId)

        if principal not in desired and principal in actual:
            if membershipOwnedByThisPolicy(principal, groupId):
                planAuthorizedRemoval(principal, groupId)
            else:
                openOwnershipReview(principal, groupId)

    applyApprovedChangesIdempotently()
    verifyDirectoryMembershipAndTargetEntitlements()
    writeAuditAndExceptions()
```

This pseudocode illustrates the approach, not production code. Real systems require transactions, event versions, concurrency handling, rate limiting, group nesting handling, rollback, and approvals for high-risk changes.

### 13.4. Preventing Stale Events from Re-Creating Access

If an old Joiner event arrives after a Leaver event, IAM could accidentally re-add the user to default groups. Check the **source version** and latest lifecycle state right before writing membership. For late-arriving events, ignore them or recompute desired state rather than re-applying permissions from an old snapshot.

## 14. Edge Cases and Exceptions

### 14.1. Renaming or Moving a Group

A group may change its `cn` or DN; name-only jobs might assume the old group vanished and create a new one, duplicating mappings or dropping memberships.

Solution: use **stable identifiers**, handle rename/move events, and reconcile both name and ID. If a platform lacks sufficiently stable IDs, establish a controlled correlation and migration strategy.

### 14.2. Deleting a Group with Members or Permission Mappings

Deleting a group granting permissions across many applications can cause major outages. Before retiring:

- Identify the group owner and rationale.
- List direct/effective members, nested parents, and role mappings.
- Classify permissions that are still needed.
- Plan migration to a replacement group if applicable.
- Remove mappings, block new assignments, and handle sessions/tokens holding old rights.
- Verify zero remaining dependencies and archive audits per policy.
- Delete the object only when retention and change approval allow.

Never delete a group solely because its name starts with `old-`.

### 14.3. Nested Cycles

A directory may allow or forbid group cycles depending on the product. Reconciliation algorithms need depth limits, a `visited` set, and alerts when encountering anomalous structures to avoid infinite group membership evaluation.

### 14.4. Manually Created Groups Outside IAM

An application may contain a local group created by an admin. If IAM is unaware of it, it may carry unreviewed sensitive roles.

Import into inventory, identify owner and valid source, and bring it into the catalog or retirement plan; do not arbitrarily assign all out-of-band groups to random identities.

### 14.5. Disabled Accounts Retaining Directory Membership

Many systems retain memberships on disabled accounts to preserve metadata or aid auditing. That alone does not prove the account can log in; conversely, **if the account is re-enabled**, old permissions could return.

Therefore, Leaver procedures require clear policies on retaining/removing groups, audit preservation, and **rehire recertification**.

### 14.6. Large Groups

Groups with tens of thousands of members can impact LDAP search performance, bloat tokens with excessive claims, slow provisioning batches, and strain reconciliation.

Design pagination/ranged retrieval per product capability, indexed queries, and rate limiting, and never assume an API returns the entire list in one response. **Never silently truncate members** and mark a snapshot as complete.

## 15. Security Governance for the Group Directory

### 15.1. Least Privilege for Directory Administration Accounts

Connectors or operators should not have permission to edit all groups if they only manage one application's groups.

A suitable authorization model:

| Subject | Reasonable permissions | Should not get by default |
|---|---|---|
| **HR source connector** | Provide verified HR data | Directly editing domain admin groups |
| **IAM/IGA policy engine** | Compute desired access and orchestrate within ownership scope | Self-granting permissions outside policy |
| **Provisioning connector** | Read/write delegated groups | Unrestricted directory-wide permissions |
| **Group business owner** | Approve purpose and members per policy | Changing directory-wide security settings |
| **Directory admin** | Manage schemas, group structures, and incidents | Bypassing approvals for sensitive business permissions |
| **Auditor** | Read logs, membership snapshots, evidence | Editing memberships during reviews |
| **PAM operator** | Grant/revoke privileged access per workflow | Maintaining standing indefinite privileges |

Whether using LDAP bind, AD delegated permissions, or cloud APIs, restrict **scope, credentials, duration, and actions**. Change logs must show which person or service principal executed the action.

### 15.2. Preventing Privilege Escalation via Groups

Common misconfigurations:

- Users edit their own `department` attribute and fall into a dynamic admin group.
- Auto-provisioned accounts are added to an "all-admins" group.
- A baseline-named group is nested inside a privileged group.
- An overly privileged connector suffers a workflow bug and alters broad access.
- An admin edits a SaaS group-to-role mapping without Security review.
- Old roles persist in tokens or sessions after group removal.

Required controls: authoritative attributes, SoD, mapping change approvals, scoped connector privileges, drift detection, step-up/PAM for high privileges, and target readback.

### 15.3. Directory Data and Privacy

Directories often hold HR and contact attributes. Do not emit every attribute into SAML/OIDC group claims, API responses, or audits for all applications. Apply **data minimization**: transmit only the identifiers/groups needed for authorization, protect sensitive fields, and define snapshot retention.

Likewise, a group-reading connector should not have permission to read all HR data unnecessarily.

## 16. Auditing and Measuring Group Directory Quality

Audit event example upon member removal:

```json
{
  "eventType": "GROUP_MEMBERSHIP_REMOVED",
  "identityId": "IDN-2401",
  "accountId": "DIR-U-901",
  "canonicalGroupId": "GRP-CRM-READERS",
  "directoryGroupId": "DIR-G-402",
  "targetDirectory": "CORPORATE_DIRECTORY",
  "reason": "MOVER_ROLE_CHANGED",
  "sourceEventId": "HR-MOVE-2201",
  "sourceVersion": 19,
  "policyVersion": "group-access-v4",
  "requestedBy": "IAM-JML-WORKFLOW",
  "applyState": "APPLIED",
  "readbackState": "VERIFIED",
  "targetAppReview": "VERIFIED",
  "correlationId": "IAM-GROUP-8812"
}
```

This is an illustrative schema. Do not include passwords, access tokens, private keys, or unrelated HR data in logs.

### 16.1. Operational Metrics

| Metric | Meaning |
|---|---|
| **Group ownership coverage** | Proportion of groups with both a business owner and technical owner |
| **Membership accuracy** | Proportion of direct memberships matching desired policy |
| **Excess membership count** | Accounts in groups outside valid conditions |
| **Missing membership count** | Eligible accounts not yet added |
| **Nested privilege anomaly count** | Unintended permission paths via nesting |
| **Orphan/unlinked group count** | Groups lacking mapping, owner, or valid need |
| **Joiner group provisioning latency** | From eligibility milestone until membership is read back |
| **Mover/Leaver revocation latency** | From loss of eligibility until permissions are verified revoked |
| **Directory-to-app sync lag** | Latency from directory to target |
| **Reconciliation exception age** | Duration membership discrepancies remain unresolved |
| **Group review completion rate** | Proportion of access reviews completed within cycle |
| **Unauthorized membership change incidents** | Membership/mapping changes outside approved sources |

KPIs must specify the system, tenant, denominator, snapshot timestamp, completeness, and definition of `VERIFIED`. **Writing successfully to the directory does not mean application permissions have changed.**

### 16.2. High-Priority Alerts

- A Leaver account remains in a group granting production access.
- A new baseline group is nested inside a privileged group.
- An unfamiliar account is added to an administrative group.
- Directory and application memberships diverge beyond the sync SLA.
- Finance group membership spikes suddenly after a rule change.
- Provisioning connectors fail in bulk or lack read permissions.
- A group owner is disabled while the group still holds high roles with no accountable owner.
- App tokens still carry old roles after a Mover in sensitive flows.

Alerts should link to an owner, risk severity, and remediation runbook. For systems lacking full logs/readback, document the limitation rather than falsely reporting "secure."

## 17. Case Study Exercise: Nested Groups Causing Excessive Privileges

**Scenario:** An organization uses on-prem AD, syncs to an IdP, and supplies groups to a CRM. User Lan belongs to `sales-team`. An administrator adds `sales-team` as a member of `all-staff`. Previously `all-staff` only had wiki read access, but later another project accidentally mapped `all-staff` to the `crm-export-full` role.

That week:

- Lan undergoes a Mover from Sales to Finance.
- IAM removes Lan's direct membership in `sales-team`.
- One AD replica has not received the change yet.
- The CRM application holds a session with old role claims.
- Contractor An's contract just expired, but a local app account remains active.

### 17.1. Questions

1. Which group is actually the source creating the unintended `crm-export-full` privilege?
2. Why would inspecting only Lan's direct groups miss the risk?
3. What is the difference between directory drift, app role drift, and stale tokens/sessions?
4. For Lan's Mover, what steps are needed besides removing `sales-team`?
5. Can contractor An be handled solely by removing an AD group?
6. Which changes require review/approval to prevent recurrence?
7. What evidence demonstrates that permissions were truly revoked?

### 17.2. Solution Walkthrough

**Step 1 — Trace the permission path.** The `sales-team` group can indirectly carry permissions from `all-staff`; the `all-staff → crm-export-full` mapping is a major root cause of the improper privilege expansion. Both direct and transitive memberships plus all mappings to the CRM must be inspected.

**Step 2 — Check multiple layers.** Primary AD changed, yet a replica may be stale. Cloud IdP needs sync time, and the CRM session may retain old claims. Removing the user in AD cannot be treated as sufficient proof that CRM permissions are gone.

**Step 3 — Handle the Mover.** Recompute desired groups for the new role, remove invalid Sales groups, address app-local entitlements, and handle revocable sessions/tokens. Grant Finance groups per approval and SoD without copying Sales roles.

**Step 4 — Handle the contractor Leaver.** Confirm the contract source and effective date; disable the app-local account, revoke sessions/tokens/roles, and block all related login paths. Removing the directory group is only one piece.

**Step 5 — Fix governance.** Enforce owners and reviews for group-to-role mappings, evaluate nested-group impact before changes, restrict connector permissions, alert when broad groups receive elevated permissions, and run periodic reconciliation.

**Step 6 — Readback.** Verify membership in the directory and IdP, actual permissions in the CRM, invalidation of relevant sessions/tokens, and audit open exceptions.

### 17.3. True/False Questions

1. "A group directory stores membership relationships and does not necessarily enforce authorization itself."
2. "Every standard LDAP server automatically computes the `memberOf` attribute for users."
3. "`groupOfNames` typically uses `member` with DN values."
4. "`posixGroup`/`memberUid` always stores user DNs."
5. "SCIM `Group.members[].value` is interpreted as the resource ID at the SCIM target."
6. "A single group-to-role change can grant permissions to an entire broad group without editing individual users."
7. "Group nesting is expanded identically to Active Directory by every SaaS app."
8. "On Mover, you only need to add new groups; old groups should be kept to avoid disruption."
9. "Removing a user from a group in the directory proves every app session has lost the old role."
10. "A renamed group can retain the same stable object identifier."
11. "An incompletely paginated directory snapshot is sufficient basis to conclude all members are absent."
12. "Leaver must handle accounts, sessions, credentials, and app-local permissions beyond directory groups."
13. "A service account should belong to employee groups by default for easier management."
14. "Stable IDs and owners should be used to reconcile groups across AD, IdP, and SCIM."
15. "A group's effective rights can be affected by nested groups and permission mappings at the application."

**Answers:** 1 True; 2 False; 3 True; 4 False; 5 True; 6 True; 7 False; 8 False; 9 False; 10 True; 11 False; 12 True; 13 False; 14 True; 15 True.

## 18. Key Principles to Remember

1. **The group directory stores groups and memberships; applications and policies decide actual permissions.**
2. **Groups, roles, entitlements, identities, and accounts are distinct**; a group may merely classify or grant direct/indirect permissions.
3. **LDAP has multiple group object classes/attributes**, while AD, cloud IdPs, and SCIM have their own representations and semantics.
4. **Stable identifiers matter more than display names/DNs** to avoid misassignment or duplication upon renames, OU moves, or multi-tenant sync.
5. **Nested groups can broadly expand privileges**; evaluate effective memberships and group-to-role mappings.
6. **Both static and dynamic groups require authoritative data**, owners, eligibility-loss conditions, and readback.
7. **Joiner grants groups when eligible; Mover recalculates and removes old rights; Leaver blocks accounts/sessions/permissions**, not merely deleting memberships.
8. **SSO group claims, SCIM Group provisioning, and application roles are separate layers** that may lag or retain stale caches.
9. **Least privilege, SoD, connector permissions, approvals, and reviews** apply both when editing group members and when editing group-to-role/nesting links.
10. **Desired-versus-actual reconciliation, event versioning, and idempotent retries** prevent group drift, mis-grants, and post-Leaver re-provisioning.
11. **Audits and effective-permission evidence** confirm revocation succeeded—not merely directory API responses.

Strong **Group directory** governance helps organizations translate workforce changes into consistent access permissions while controlling risk. Integrated with HRIS, Identity Lifecycle, IdP, SSO, SCIM, RBAC/ABAC, and auditing, groups become a traceable mechanism for granting and revoking access, minimizing residual permissions across **Joiner–Mover–Leaver**.
