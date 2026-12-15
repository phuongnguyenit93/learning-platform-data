# Group and Role Mapping in IAM Migration

> **Chapter:** IAM migration  
> **Topic:** Group and role mapping  
> **Scope:** Identity lifecycle management in Identity and Access Management (IAM) under Joiner–Mover–Leaver (JML), from verification, account creation, and provisioning to reviews and revocation upon role changes. Content connects directories, IdPs, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **group**, **role**, **permission**, **entitlement**, **claim**, **membership**, and **effective access** when migrating IAM systems.
2. Inventory groups/roles across directories, IdPs, IAM/IGA, applications, and privileged systems; identify owners and authoritative sources for each permission.
3. Build a **group and role mapping table** based on business semantics and permission scope rather than merely display names.
4. Migrate direct memberships, nested groups, dynamic groups, and attribute-based roles without over-provisioning or dropping required access.
5. Maintain Joiner–Mover–Leaver behaviors across SSO, SCIM/APIs, RBAC/ABAC, direct grants, and non-SSO systems.
6. Design pilots, allowed/denied authorization tests, reconciliation, cutover, rollback, and monitoring metrics.
7. Prevent role explosion, residual privileges, SoD conflicts, ownerless service accounts, and bulk changes triggered by faulty data sources.

**Central problem:** An enterprise migrates from Active Directory (AD) and a legacy CRM app to a new directory/IdP and new CRM. Group **GG_Sales_HCM** in the old system holds both sales reps and managers, whereas role **SalesManager** in the new CRM defaults to viewing all customers tenant-wide. How do you build a group-and-role map that preserves required functionality without turning someone limited to one customer team into a company-wide viewer?

## 2. Understanding the group, role, and permission layers

These terms are often used interchangeably in conversation, yet their differences determine migration outcomes.

| Component | Meaning | Example |
|---|---|---|
| **Identity / principal** | Recognized and authenticated subject | Employee, contractor, service account |
| **Group** | Collection of principals or other groups with an owner and membership rules | Sales-HCM group in the directory |
| **Role** | Role with a clearly defined set of permissions/functions | CRM team reader, invoice approver |
| **Permission** | An allowed action on a resource type or scope | `customer.read`, `invoice.approve` |
| **Entitlement** | Actual permission assigned to a principal or account in a system | User A holds role TeamReader in tenant X |
| **Claim** | Data in an assertion/token sent from IdP to application | Department, group identifier, role name |
| **Membership** | Membership relationship of a principal to a group/role per policy | Person-007 in Sales-HCM |
| **Effective access** | Real access after applying all policies, scopes, conditions, and denies | User reads HCM team records, cannot read Hanoi team records |

A group may exist solely for notifications, email distribution, or display; **not every group grants security permissions**. A directory security group may map to an application role, while other apps maintain separate local roles.

A **role** is a business or technical concept carrying specific permissions. Sharing the name "Manager" across two systems does not guarantee identical permissions, resource scope, or management conditions.

### 2.1. Path from subject to effective access diagram

~~~mermaid
flowchart LR
    SRC["HRIS / contract source"] --> IAM["IAM/IGA: JML, role catalog"]
    IAM --> ID["Canonical identity"]
    ID --> G["Directory/IdP group"]
    G --> R["Application: role binding"]
    IAM --> SCIM["SCIM/API provisioning"]
    SCIM --> R
    R --> E["Permission / entitlement"]
    E --> P["Policies by tenant, team, record"]
    P --> ACT["Effective access"]
    IAM --> AUDIT["Reconciliation and audit"]
    ACT --> AUDIT
~~~

The authentication flow (SSO) and provisioning flow (SCIM/APIs, group/role binding) can run independently. A user being able to sign in via the new IdP **does not prove** old roles were revoked inside the application.

## 3. Security invariants to preserve during mapping

Before changing groups or roles, agree on these non-negotiable conditions:

| Invariant | How to prove |
|---|---|
| **Same subject keeps stable linkage** | Old/new accounts share the same verified canonical identity |
| **Permissions never exceed policy** | Compare effective permissions, not role names |
| **Every grant has a valid justification and owner** | Entitlement catalog, approval, expiry, and audit |
| **Movers do not retain expired roles** | Test new grants **and** old role revocations, including direct grants |
| **Leavers lose access across all targets within SLA** | Test IdP, SCIM, app-local accounts, tokens, and sessions |
| **SoD is not broken after role consolidation** | Check conflicting permission combinations semantically |
| **Privileged groups are monitored separately** | Owner, approval, MFA/PAM, and access reviews |
| **No loss of traceability** | Mapping version, policies, events, actor, approver, before/after |
| **Faulty sources do not cause wrong bulk grants/revocations** | Guardrails, dry-run, quarantine, and writer pause |

Some permissions may intentionally change post-migration for business needs, but **every scope change must be approved** and tested on real resources. Never label such a gap "equivalent" if the new role grants more.

## 4. Current-state assessment: from membership to effective access

### 4.1. Inventorying every group and role

Each group/role needs a minimal profile:

- Immutable or system-scoped ID; name, namespace, tenant, owning directory/application.
- Type: security group, distribution group, dynamic group, nested group, application-local group, privileged group.
- Business owner, technical owner, approver, and authoritative source for membership.
- Purpose, eligible population, join/leave conditions, and expiration.
- Parent/child group relationships, direct members, derived members, and exceptions.
- Target roles/permissions granted by the group; actual resources, actions, and scope.
- Update paths: HRIS→IAM, IAM→directory, IdP claims, SCIM Groups, app APIs, or manual admin.
- Member count, sensitivity tier, privileged rights, and review history.
- Revocation paths: group removal, direct role revocation, account deactivation, tokens/sessions, PAM.

Inventory example:

| Source object | Type | Actual meaning | Risk |
|---|---|---|---|
| GG_Sales_HCM | AD security group | HCM team staff read team customer data | New app maps to tenant-wide viewer role |
| GG_CRM_Export | Security group | Export summary reports | Target role can export all PII |
| GG_Fin_Approver | Business group | Approve payments within threshold | SoD conflict with payment creator |
| DL_AllStaff | Distribution list | Receive email announcements | Mistaken for an access-granting group |
| CRM_Local_Admin | Local role | Administer legacy CRM tenant | Absent from IdP exports |
| PAM_DB_Admin | Privileged group | Administer DB via approved sessions | Migration lacks PAM/MFA enforcement |
| BOT_Integration | Service principal | Call customer sync APIs | Lacks owner or managed secret |

### 4.2. Inventorying direct permission sources too

A member can receive permissions outside directory groups:

- Roles granted directly inside applications;
- Permissions shared per record/project;
- Admin rights assigned manually or via PAM;
- Filesystem ACLs, database grants, and cloud resource policies;
- OAuth delegated consents, personal access tokens, or API keys;
- Guest/partner permissions per contract;
- Temporary ticketed permissions or unexpired exceptions.

Exporting groups only from AD can miss all of these. You must **reconcile actual access at targets** and plan how to handle out-of-band permissions.

### 4.3. Capturing baselines and assessing reliability

Save a controlled snapshot of the group catalog, direct/indirect memberships, role bindings, app entitlements, SoD violations, active/inactive accounts, and audits. Tally ownerless groups, unused groups, local permissions, and missing attributes.

A **baseline** separates pre-existing drift from newly introduced migration errors. Snapshots should record source timestamps/versions with data protection; do not collect passwords, secrets, or raw access tokens.

## 5. Identity continuity: group and subject keys have distinct scopes

### 5.1. Do not treat group names as durable identifiers

Groups can be renamed, moved across OUs, moved across tenants, receive new object IDs, or be recreated. Two identically named groups in two organizations can carry different permissions.

| ID / attribute | Scope and usage | Notes |
|---|---|---|
| **Canonical person ID** | Real subject in identity registry | Durable, email-independent |
| **Directory object ID/GUID** | User/group in a specific directory | Changes when recreated in another tenant |
| **AD SID** | Security identifier in Windows | ACLs may reference old SIDs; not equal to group name |
| **Group DN** | LDAP path of the group | Changes when moving OUs |
| **IdP group ID** | Group inside the IdP tenant | Claims may carry ID or name depending on config |
| **SCIM Group id** | Group resource in target app | Must use the ID from that exact service provider |
| **App role ID** | Role in application/tenant | Changes when switching products or tenants |
| **Display name** | Label for operators | Easily duplicated/renamed; never the sole automatic key |
| **OIDC issuer + sub** | Federated user ID in OIDC | Never substitute email for subject when linking |

Maintain a group and account **crosswalk**: `source system + tenant + source group ID → target system + tenant + target group/role ID`, alongside canonical person IDs for verified members.

### 5.2. Mappings must include tenant and account type scope

One person may hold a regular account, a separate admin account, a guest account in a partner tenant, and responsibility for a service identity running jobs. Never merge all accounts into one target account simply due to shared email.

A group in tenant A may share a name with a group in tenant B while having different owners and permissions. **Source namespace** is a mandatory part of the mapping key; **type** and **scope** prevent mistaking notification groups for security groups.

### 5.3. Illustrative crosswalk example

~~~yaml
mappingVersion: 4
source:
  system: old-ad
  tenant: corp-vn
  groupId: old-guid-1001
  displayName: GG_Sales_HCM
  groupType: security
target:
  application: crm-cloud
  tenant: corp-vn
  roles:
    - roleId: team-reader
      scope:
        kind: team
        value: hcm
ownership:
  businessOwner: sales-ops-owner
  securityApprover: iam-role-owner
mappingStatus: verified
evidenceRef: entitlement-review-2026-q4
~~~

This is an **illustrative contract** for the lesson, not standard SCIM or IdP syntax. The core point is mapping **both role and scope**, with traceability to provenance, owner, approval, and version.

## 6. Determining authoritative sources for memberships and roles

No single system always owns all permissions.

| Attribute / decision | Typical authoritative source | Who writes to target? |
|---|---|---|
| Active worker, department, manager | HRIS / HR source | Orchestrated by IAM/IGA |
| Active contractor, sponsor | Vendor/contractor management | IAM/IGA or designated connector |
| Canonical identity and account links | Identity registry | Approved account-linking engine |
| Position-based business roles | IAM/IGA + business owner | Entitlement/provisioning engine |
| Ticket-approved roles | IGA workflow or app owner | Connector or delegated admin |
| Attribute-driven dynamic groups | Policy engine or IdP per design | Authoritative group engine |
| Specialized local roles | Application owner per contract | App or IAM, one clear writer |
| Privileged roles | PAM/IAM + security approver | Governed PAM/workflow |
| Service identity permissions | Service owner / workload registry | Workload platform/connector |

Designate a **single writer** per entitlement and phase. If both IdP groups and app-local roles can grant similar access, decide who holds final authority and whether revocations sync.

### 6.1. Separating authoritative membership from observed membership

An employee belongs to the Sales team because HR confirms it and IAM policy computes it. An old directory membership sitting in place does not prove ongoing eligibility. During migration:

1. Read **desired membership** from authoritative sources/policies.
2. Compare against **actual membership** in directory/IdP/apps.
3. Account for approved exceptions.
4. Update according to effective time and rule version.
5. Revoke unjustified memberships, including associated app-local entitlements.

## 7. Mapping group → role by semantics

### 7.1. Five common mapping patterns

| Mapping pattern | Scenario | Governance |
|---|---|---|
| **1 group → 1 role** | Old FinanceReader group and target role share permissions and scope | Verify behavior, owner, and negative tests |
| **1 group → many roles** | Old group bundled read, edit, export; target splits them | Grant only justified roles; do not copy a default bundle |
| **Many groups → 1 role** | Two old groups represented one business function | Verify consolidation does not accidentally widen scope |
| **Group → role + scope attribute** | Sales_HCM → TeamReader scoped only to HCM team | Mandatory record-level/tenant-level testing |
| **Unmapped** | Email lists, ownerless groups, obsolete roles | Drop only after dependency assessment; track exceptions |

Mappings may also **switch from roles to ABAC**, or **replace an old role with a different approved permission**. Never treat every mapping as a rename.

### 7.2. Example matrix

Suppose the legacy CRM has three groups (and related entries):

| Source group | Old actual permissions | Proposed target | Mandatory test |
|---|---|---|---|
| GG_Sales_HCM | Read/edit HCM team customers | TeamReader + TeamEditor, scope=HCM | Cannot read/edit other teams' customers |
| GG_Sales_Export | Export reports for assigned team | ExportTeamData, scope=team | Cannot export tenant-wide data |
| GG_Fin_Approver | Approve payments up to threshold | FinanceApprover with policy limit | Cannot self-approve own created vouchers |
| GG_CRM_Admin | Manage old CRM settings | Least-privilege admin roles, re-approved | Do not grant global admin by default |
| DL_Company_News | Announcement mailing list | Do not map to entitlement | Produces zero app permissions |

Each row needs an owner, approver, reference to old permission docs, mapping version, rollback plan, and verification status. Permissions lacking equivalents must go to review.

### 7.3. Evaluating equivalence

Do not check `"old role name == new role name"`. Compare the triple:

**(action, resource, scope)** plus conditions such as MFA, validity period, SoD, tenant, ownership, or classification.

Example:

- Old: **`customer.read`** on HCM team records.
- New: **`customer.read`** across the entire tenant.
- Conclusion: **not equivalent**, even if both roles are named `SalesReader`.

Build a **permission diff**:

| Behavior | Allowed in old | Projected in new | Decision |
|---|---|---|---|
| Read HCM customers | Yes | Yes | Keep |
| Edit HCM customers | Yes | Yes | Keep when role matches |
| Read Hanoi customers | No | Yes | Wrong: must restrict scope |
| Export tenant-wide data | No | Yes | Wrong: do not grant |
| Configure admin settings | No | No | Keep denied |

**Negative authorization** is as important as positive testing. Merely signing in and opening a few valid records can miss privilege escalation.

## 8. Nested groups, dynamic groups, and group ownership

### 8.1. Direct and indirect membership

Example:

~~~text
user: person-0142
  memberOf: GG_Sales_HCM
GG_Sales_HCM
  memberOf: GG_CRM_Readers
GG_CRM_Readers
  grants: crm.team.read
~~~

A user may not appear directly inside **GG_CRM_Readers** yet still inherit access via nesting. Some applications, IdPs, or SCIM connectors **do not support nested memberships the same way AD does**.

When migrating:

1. Collect **`user → group`** and **`group → parent group`** membership edges.
2. Classify authoritative edges vs. exceptions.
3. Detect group cycles, excessive nesting depth, empty groups, and cross-tenant groups.
4. Compute **effective membership** per target policy; never assume targets automatically expand nested groups.
5. If flattening is needed, generate direct memberships only from trusted sources, recording justification and version.
6. When a source membership is removed, recompute effective membership to revoke properly without missing grants via alternate paths.

**Group cycles:** A containing B and B containing A must not cause infinite traversal; track a visited set and handle per policy.

### 8.2. Dynamic groups

Dynamic groups may rely on expressions such as **`department=finance`** and **`employmentType=employee`**. Migration must port:

- Evaluation rules and attribute code tables;
- Authoritative sources, effective times, and membership computation latency;
- Approved exclusion lists;
- Handling for `null`, `unknown`, or unsynced attributes;
- Whether the target product supports identical operators/semantics.

If the new IdP evaluates rules differently, the same employee may be added or removed erroneously. Compare results on a representative user set and faulty test inputs before production rollout.

### 8.3. Never mix notification groups with security groups

Distribution lists and collaboration groups serve email or chat, carrying no access meaning. "Importing all groups" and assigning application roles by name pattern risks policy-violating grants. Maintain a catalog of group types, owners, and explicit **no-access** mappings for unrelated groups.

## 9. SoD conflicts and privileged roles

### 9.1. Checking SoD by effective permissions

**Separation of Duties (SoD)** prevents one principal from holding conflicting business privileges simultaneously, such as:

- Creating a vendor and approving payment to that same vendor;
- Creating an expense request and giving final approval;
- Administering accounts and self-approving one's own admin privileges.

If the old system separated **Requester** and **Approver** roles, yet the target **FinanceManager** role merges both, a 2→1 mapping breaks SoD even though the total role count drops.

Evaluate the **effective action set** after expanding roles, nested groups, and direct grants; test role combinations before applying.

### 9.2. Privileged Access Management (PAM)

Groups like Domain Admins, Cloud Owners, Security Admins, Database Admins, and CI/CD Admins require dedicated workflows:

- Inventory privileged accounts, service principals, break-glass accounts, and owners;
- Re-approve sensitive permissions, preferring **just-in-time / just-enough privilege** where supported;
- Enforce appropriate MFA, independent approval, session monitoring, and secret rotation;
- Never automatically map legacy "Admin" roles to org-wide admin;
- Plan to disable legacy trusts/credentials post-cutover;
- Test sessions, tokens, or keys issued prior to revocation.

Temporary privileges granted for migration need an **expiry, owner, ticket, and post-go-live access review**.

## 10. SSO, OIDC/SAML, and role/group claims

### 10.1. Authentication does not automatically guarantee authorization

An IdP authenticates principals and includes group/role claims. Applications decide how to identify users and grant actual access. Depending on the product, claims may carry:

- Group display names;
- Group object IDs;
- Role names/IDs;
- Department, tenant, team, or ABAC attributes.

**OIDC does not standardize a universal group claim across all IdPs.** Vendors vary in claim formats, group count limits, and overage handling. SAML Attribute Statements likewise depend on each SP's metadata/contract.

### 10.2. What to verify when changing IdPs

| Component | Test question |
|---|---|
| **OIDC issuer + sub** | Does the app link the right user or create another account when issuer/sub changes? |
| **SAML issuer/NameID** | Does the SP identify the right principal after changing trust/NameID format? |
| **Group claim ID/name** | Does the app match by ID or string, and is it case-sensitive? |
| **Nested membership** | Does the IdP/app expand nested groups or check only direct groups? |
| **Group overage** | When group count exceeds limits, does the app use the supported fallback mechanism? |
| **Token lifetime/cache** | Does removing a group revoke access on time, or do old tokens stay valid? |
| **Role/tenant scope** | Do claims carry enough context for authorization decisions? |
| **MFA/conditional access** | Do sensitive permissions still enforce required authentication steps? |

**Never** accept an ID token or access token from one system as proof of permissions in another without validating issuer, audience, signature, expiration, and policy. Tokens may have been issued before a role was revoked; session/refresh token revocation or lifetime limits must match platform capabilities.

## 11. Mapping groups and roles via SCIM/API provisioning

### 11.1. What resources does SCIM manage?

SCIM 2.0 standardizes Users, Groups, and resource operations between clients and service providers, though each provider has specific implementation behaviors.

- **`User.id`** and **`Group.id`**: IDs assigned by the target service provider;
- **`externalId`**: client-managed value to link resources, not a global ID by default;
- **`Group.members`**: list of member resources whose `value` references resource IDs at the **target SP**;
- **`Group.displayName`**: label that can change or collide by context; should not be the sole matching key;
- **`User.groups`**: depending on schema/capability, typically reflects memberships read-only; do not assume writing `user.groups` alters memberships;
- **`active`**: user status at the SP; disabling a user does not guarantee all tokens or direct roles are revoked.

Never treat an old AD/IdP `Group.id` as equal to the new SCIM provider's `Group.id`.

### 11.2. Illustrative Group resource example

~~~json
{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:Group"],
  "displayName": "CRM-Team-HCM-Readers",
  "externalId": "iam-group-sales-hcm-reader",
  "members": [
    {
      "value": "target-user-1042",
      "type": "User"
    },
    {
      "value": "target-user-2058",
      "type": "User"
    }
  ]
}
~~~

This example uses fake IDs. **`members.value`** must be the actual target resource ID recognized by the SP. Never copy an old AD SID, user email, or canonical person ID there if the SP expects a SCIM `User.id`.

### 11.3. Controlled membership PATCH

Example adding one user to a target group via SCIM PATCH:

~~~json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "add",
      "path": "members",
      "value": [
        {
          "value": "target-user-3117",
          "type": "User"
        }
      ]
    }
  ]
}
~~~

This payload is illustrative; verify the target `Group.id`, URI, authorization, and how the provider handles errors/duplicates. For **remove**, target only the specific member using provider-supported PATCH syntax; avoid **replacing the entire `members` list** when removing a single person.

### 11.4. Limits to test

- Do Group CRUD, PATCH, and member filtering behave as documented by the provider?
- Are nested groups or dynamic groups supported?
- When a User is disabled, do memberships and direct roles automatically become inactive?
- Does the app map Groups to roles by ID or name? Are tenant rules enforced?
- How are API rate limits, retry/backoff, ETag/versioning, and eventual consistency handled?
- When switching SCIM clients, can you **link existing resources** instead of creating duplicates?
- Does an API success response actually change permissions inside the app, or is extra delay/reconciliation needed?

SCIM Group membership is only part of provisioning. **App-local roles, direct grants, delegated permissions, and credentials** often require separate APIs or workflows.

## 12. RBAC, ABAC, and contextual authorization

### 12.1. RBAC does not replace all data constraints

RBAC tells which roles hold permissions. However, many permissions depend on scope:

- Team HCM reads only HCM records;
- Managers read only direct reports' data;
- Contractors access only projects under active contracts;
- Staff export only data matching approved classification;
- Sensitive rights apply only during an approved window.

**ABAC** uses subject, resource, and context attributes to authorize access. When migrating a role catalog, also migrate rules referencing attributes like department, cost center, `employmentType`, location, manager, or ownership.

### 12.2. Illustrative policy

~~~text
allow customer.read when:
    person.lifecycleState == ACTIVE
    AND person.businessRole includes SALES_READER
    AND person.teamId == resource.ownerTeamId
    AND person.tenantId == resource.tenantId

allow customer.export when:
    person.lifecycleState == ACTIVE
    AND person.businessRole includes SALES_EXPORT_APPROVED
    AND approval.isValidAt(now)
    AND resource.classification <= approval.allowedClassification
~~~

This is pseudocode, not syntax for any specific authorization engine. Test actual app/gateway behavior using appropriate test data.

### 12.3. Mapping attribute values before evaluating policies

If the old HRIS uses **FIN-01** while the new source uses **Finance**, mapping groups by raw strings can drop or mis-grant permissions. Attribute mapping must perform **authoritative normalization** before IAM evaluates policies.

Values like **`unknown`, `null`, `missing`, `inactive`** must never default into a powerful role. When attributes are untrusted, route dependent grant decisions to a controlled review queue. For valid verified leaver events, continue prioritizing revocation per policy.

## 13. Joiner–Mover–Leaver in group/role mapping

### 13.1. Joiner

When a new employee joins:

1. Identity source confirms status and effective date.
2. IAM verifies canonical identity and existing accounts to avoid duplicates.
3. Policy determines initial business roles from department, job function, manager, contract.
4. Role mapping creates group memberships or entitlements in target apps.
5. IdP/SSO, MFA, and SCIM/APIs are configured with least privilege.
6. Sensitive accounts/permissions take effect only at the effective time and with approval.
7. Reconciliation proves the right accounts, right roles, and no out-of-scope access.

Staging an account before the start date does not authorize activating all permissions immediately.

### 13.2. Mover

When changing roles, **revocation is at least as important as new grants**.

For example, employee Minh transfers from Sales-HCM to Procurement:

- Remove from Sales groups per policy;
- Revoke `TeamEditor`, `SalesExport`, and unjustified direct grants;
- Grant new Procurement roles after SoD checks and approvals;
- Apply time-bound handover policy if overlap is genuinely required;
- Verify tokens/sessions/caches and every app with local permissions;
- Log effective time, before/after roles, and approving owner.

**Mistake:** Adding the Procurement group in the IdP while leaving old Sales groups and CRM app-local roles intact. After a few transfers, the user accumulates ever-broader access (**access creep**).

### 13.3. Leaver

When an authoritative source confirms a departure:

- Disable corresponding sign-in paths;
- Remove/revoke groups, app roles, delegated permissions, and privileged access;
- Revoke API tokens, refresh tokens, SSH keys, or sessions per system capability;
- Reassign ownership of managed resources and service accounts;
- Reconcile actual state across directory, IdP, SCIM, PAM, and non-SSO apps;
- Measure revocation latency against SLA.

**Never** treat a user disappearing from a batch export as proof of a leaver. If an export is empty due to a network error, mass-removing groups can trigger a major outage.

### 13.4. Rejoiners, contractors, and temporary leave

| Status | Principle |
|---|---|
| **Rejoiner** | Re-verify subject; compute permissions from current state, do not auto-restore old roles |
| **Contractor expiry** | Authoritative contract/partner source dictates access expiration |
| **Leave of absence** | Apply temporary suspension/restriction policy; do not equate with permanent leaver |
| **Guest/partner** | Tie roles to sponsor, tenant, and expiry; review periodically |
| **Service account owner leaves org** | Transfer owner and review scope/secrets before continuing workload |

## 14. Non-human accounts and machine-to-machine permissions

Workloads such as bots, CI/CD agents, sync jobs, service accounts, and OAuth client-credential apps typically lack direct HRIS records.

Maintain a **non-human identity registry** tracking:

- Workload/principal ID, system/tenant, business purpose;
- Accountable owner, backup owner, and department;
- Granted groups/roles/API scopes/permissions;
- Where credentials, certificates, or federated workload trusts are managed;
- Expiration, access review schedule, rotation/revocation, last-used, and audit;
- Production dependencies and handover plan when an owner departs.

Mapping machine groups to new roles must enforce the **least privilege actually needed by the job**. Never dump every service account into Global Admin merely to restore integrations quickly. When a human owner departs, manage **ownership lifecycle** independently of the workload's account state; avoid breaking critical jobs while rejecting ownerless bots.

## 15. Designing a versioned mapping contract

The mapping table should be governed as a **data and authorization contract** that can be read, reviewed, tested, and audited.

| Field | Role |
|---|---|
| mappingId/version | Identifies mapping version |
| sourceSystem/sourceTenant/sourceGroupId | Source group in its exact namespace |
| sourceGroupType | Security, distribution, dynamic, privileged, application-local |
| sourceEffectivePermission | Verified actions/scope |
| targetSystem/targetTenant | Target application or directory |
| targetGroupIds/targetRoleIds | Resource/role IDs to assign |
| targetScope | Team, project, tenant, resource, or ABAC attributes |
| matchingRequirements | Identity/linking rules and account types |
| membershipRule | Direct, nested expansion, dynamic evaluation, exceptions |
| SoD/riskTier | Conflicts and sensitivity tier |
| authority/writer | Authoritative source and executing connector |
| effectiveDate/expiry | Permission activation and expiration times |
| owner/approver/evidence | Accountability and equivalence evidence |
| validation/failureAction | Testing, hold, quarantine, reject |
| audit/reconciliation | Post-provisioning verification method |

### 15.1. YAML contract example

~~~yaml
mappingId: sales-hcm-to-crm-v2
version: 2
source:
  system: old-ad
  tenant: corp-vn
  groupId: old-guid-1001
  groupType: security
  membershipMode: direct-and-nested
target:
  system: crm-cloud
  tenant: corp-vn
  groupExternalId: iam-sales-hcm
  roles:
    - id: team-reader
      scope:
        teamId: HCM
    - id: team-editor
      scope:
        teamId: HCM
authority:
  membership: iam-policy-engine
  roleApproval: sales-business-owner
  provisioningWriter: iam-scim-connector
validation:
  checkEffectivePermission: true
  checkSoD: true
  unknownAccountAction: quarantine
  bulkChangeAction: hold-for-review
governance:
  ownerRole: sales-ops
  securityApproverRole: iam-role-owner
  evidenceRef: role-review-2026-11
~~~

This sample is an **illustrative DSL**, not a standard YAML definition for AD/IdP/SCIM. In implementation, define real schemas, error-handling logic, and test methods.

### 15.2. Distinguishing versions

- **Identity crosswalk version:** how old and new people/accounts link.
- **Group catalog version:** group IDs, types, owners, and semantics.
- **Role mapping version:** which source group → which target role and scope.
- **Attribute rule version:** how dynamic memberships are computed.
- **Policy version:** active RBAC/ABAC/SoD conditions.
- **Source event version:** which JML state is latest.

Audits must show which mapping and policy versions produced a grant, avoiding untraceable permissions after rules evolve.

## 16. Coexistence architecture and synchronization mechanisms

During transition, old and new directories/IdPs and apps may coexist. Clearly define which system is **read**, which **writes**, and which has **authority to decide permissions**.

| Phase | Role decision authority | Write path | What to control |
|---|---|---|---|
| Pre-cutover | Current IAM/IGA/owner | Old connector | Snapshots and drift baseline |
| Shadow/dry-run | Current IAM/IGA; new mapping only simulates | Old production writer | Do not create live permissions from simulations |
| Pilot/cohort | IAM/IGA per approved policy | Designated writer per target/cohort | No sync loops, no missed leavers |
| Cutover | IAM/IGA with locked mapping/role version | New writer by cohort | Delta events, idempotency, guardrails |
| Stabilization | IAM/IGA and app owner | Target writer | Reconciliation and reviews |
| Retirement | Target system accepted | Close old writers/trusts/credentials | Zero residual grant paths |

### 16.1. Preventing group synchronization loops

Example:

- Connector A writes the new Sales group from IAM into IdP-B.
- Connector B reads the old Sales group back from IdP-A and overwrites membership on IdP-B.
- A sees drift and writes again.
- B keeps syncing the old state, causing oscillation and re-granting revoked access.

Fix: designate the source of authority and writer, separate sync directions, attach events/versions, and **never blindly use arrival-time last-write-wins**.

### 16.2. Old events must not reopen revoked roles

~~~text
09:00  Minh has Sales role
09:10  Mover event to Procurement takes effect
09:12  IAM revokes Sales, grants Procurement
09:15  Old retry event "add Sales" arrives late
09:16  If applying solely by last arrival: Sales is re-granted (WRONG)
~~~

Use version/sequence numbers, effective time, idempotency, and checks against **current** desired state, especially for leavers. Retroactively corrected events must also follow authoritative source rules.

## 17. Effective membership and entitlement calculation engine

### 17.1. Safe processing principles

1. Receive source events from authenticated sources.
2. Resolve canonical identity and target account IDs with evidence.
3. Check JML status, event version, and authoritative source contract.
4. Compute membership across direct, nested, and dynamic groups; bound/quarantine bad inputs.
5. Map groups → roles/entitlements per mapping version and permission semantics.
6. Apply ABAC, scope, policy exceptions, and SoD.
7. Compute **desired entitlements**; compare against actual state.
8. Issue idempotent create/update/grant/revoke commands via authorized writers.
9. Read back actual permissions; log outcomes, alert on drift, and handle partial failures.

### 17.2. Illustrative pseudocode

~~~text
onIdentityOrMembershipEvent(event):
    requireTrustedSource(event)

    if alreadyProcessed(event.eventId):
        return NO_OP

    person = resolveVerifiedCanonicalIdentity(event)
    if person is ambiguous:
        quarantine(event)
        return REVIEW_REQUIRED

    if isStale(event, currentAcceptedVersion(person)):
        return STALE

    membership = calculateEffectiveMembership(
        person, directGroups, nestedGraph, dynamicRules
    )

    desired = evaluateCurrentAccessPolicy(
        person, membership, roleMappingVersion,
        approvedExceptions, effectiveTime
    )

    if hasSoDConflict(desired) or hasUnapprovedPrivilege(desired):
        holdForReview(person, desired)
        return HOLD

    if unexpectedMassGrantOrRevoke(desired):
        holdBulkChangeForApproval(event)
        return HOLD

    applyIdempotentlyUsingAuthorizedWriter(person, desired)
    reconcileActualAccessAndSessions(person)
    audit(event, person, roleMappingVersion, desired)
~~~

The code above is **pseudocode**. Production systems require source signature verification, concurrency control, queues, retry/backoff, partial-failure compensation, connector least privilege, and safe stop switches.

### 17.3. Considerations for large membership graphs

- Avoid infinite recursion on group cycles;
- Do not estimate permissions merely from direct group counts;
- Watch memberships crossing tenants/domains/trusts;
- Define handling for missing, deleted, or ownerless groups;
- For dynamic rules, accept bounded latency and measure reconciliation lag;
- Distinguish **membership edge sets** from **effective role sets** to handle multiple paths granting the same permission;
- When removing one membership edge, a permission disappears only if no other valid path or direct grant remains.

## 18. Testing migration by permission properties

Do not check only group counts or role counts. A 100-member group dropping to 99 may be a valid revocation; meanwhile, having all 100 members with the wrong scope still violates security.

### 18.1. Positive and negative authorization

For every sensitive mapping, build test pairs:

- User in Sales-HCM **can** read HCM team records;
- Same user **cannot** read Hanoi team records;
- User with FinanceApprover **can** approve within threshold;
- That user **cannot** approve a transaction they created if SoD forbids it;
- Contractors can access only unexpired projects;
- Leavers cannot sign in via SSO, local auth, old sessions, or in-scope API tokens.

### 18.2. Scenario groups to cover

| Test group | Examples |
|---|---|
| Identity matching | Email change, duplicates, multi-tenant guests |
| Group topology | Nested groups, cycles, empty groups, dynamic groups |
| Role equivalence | 1→many, many→1, deprecated roles |
| Scope | Tenant, team, record, field, export |
| SoD/PAM | Conflicting role combinations, admins with temporary privileges |
| Protocols | SSO claims, SCIM Groups, direct app grants |
| JML | Future joiners, movers, leavers, rejoiners, contractors |
| Failures | Incomplete source batches, API timeouts, out-of-order events |
| Recovery | Rollback with intervening JML, old tokens, service accounts |

## 19. Cutover: controlling real role changes

### 19.1. Pre-cutover steps

1. Freeze versions of the group catalog, role mappings, identity crosswalk, policies, and exception list.
2. Capture a baseline of actual memberships/entitlements with appropriate access controls.
3. Verify owners and approvers for every privileged group or sensitive role.
4. Confirm the pilot proved both **allowed** and **denied** permissions.
5. Designate single writers per system, cohort, and group/role.
6. Prepare event backlogs, delta checkpoints, rate limits, retries, rollback, and on-call staff.
7. Enable guardrails for bulk grants/revokes, mapping errors, and source quality.
8. Proceed only upon go/no-go approval from accountable decision-makers.

### 19.2. Cohort cutover

Example migrating the `Sales-HCM` group:

- Read active personnel per current JML;
- Resolve target accounts via canonical identity;
- Compute roles/ABAC scopes from approved mapping contracts;
- Provision groups/roles into the new application using target provider IDs;
- Remove obsolete old permissions while checking unexpired exceptions;
- Test SSO and real permissions on HCM and non-HCM data;
- Continue processing JML events occurring during the cutover window;
- Monitor lag, drift, and incidents before expanding cohorts.

Do not treat "user is present in IdP-B group" as sufficient if the app still assigns non-equivalent local roles.

### 19.3. Stop thresholds

Pause the faulty writer or cohort when encountering: wrong-subject mappings, unapproved privileged role grants, scope-widening permissions, leavers retaining access, incomplete source data, abnormal bulk membership removals, or sustained SCIM/API failures. Specific thresholds must follow your baseline/risk posture and be pre-approved—never default to illustrative examples.

## 20. Reconciliation and drift monitoring

**Desired state**: valid roles and permissions per identity source, IAM/IGA policies, approved mappings, and unexpired exceptions.

**Actual state**: groups and roles existing in directory/IdP/apps, actually enforced permissions, direct grants, PAM, sessions, and tokens.

| Discrepancy | Common cause | Resolution |
|---|---|---|
| Active user lacks target group | SCIM error, unmapped ID | Controlled retry/ticket; avoid duplicates |
| Leaver still holds role | Deprovisioning failed or app-local role | Revoke via proper path; verify actual access |
| Target role too broad | Mapped by name, dropped team scope | Fix policy/role and isolate sensitive access |
| IdP group right yet app role wrong | App maps by different name/claim | Fix binding; reconcile app-local entitlements |
| Nested groups missed | Target does not expand nested groups | Compute effective membership under control |
| Permissions remain after group removal | Multiple grant paths or direct grants | Identify root cause and revoke invalid access |
| Two group/role writers conflict | Bidirectional sync without authority | Pause writer, fix ownership/versioning |
| Group loses most members | Faulty source batch, full list replace | Guardrail hold and verify with source |
| SoD violated after role merge | n→1 mapping merged conflicting rights | Split roles / restrict actions, approve |
| Ownerless admin role | Forgot PAM or orphan service account | Investigate, assign owner/review, or revoke |

### 20.1. KPIs

- **Verified mapping coverage:** in-scope groups/roles with owner-verified mappings / total needing migration.
- **Membership reconciliation accuracy:** percentage of expected memberships matching actual state, separating direct and indirect.
- **Role/entitlement drift:** percentage of actual permissions or roles differing from desired state.
- **Privileged access drift:** unapproved or over-scoped privileges; prioritized above aggregate metrics.
- **SoD violation count:** active conflicting permission combinations.
- **Duplicate/orphan group rate:** unintended duplicate groups or ownerless groups.
- **Provisioning success/latency:** rate and latency of group/role changes reaching targets.
- **Leaver revocation latency:** from effective time until in-scope access paths are revoked.
- **Unresolved exception aging:** how long mapping/SoD/direct-grant cases await owner action.
- **Source/reconciliation lag:** update delay and discrepancy detection delay.
- **Token/session revocation coverage:** targets verified for revocation or expiration of old permissions.

**KPIs do not replace behavioral testing.** A role with the right name and member count can still expose out-of-scope data.

## 21. Rollback must preserve current JML

Rolling back role mappings is not just reverting group names. After cutover, valid movers, leavers, role approvals, account disables, and entitlement revocations may have occurred.

### 21.1. Recovery runbook

1. **Pause faulty writer**, log incident, preserve snapshots, mapping/policy versions, and event backlogs.
2. Identify JML changes, approvals, exceptions, and revocations effective after cutover.
3. Select the authoritative source/writer per the approved rollback plan.
4. Rebuild **desired entitlements from current state**, never blindly restoring old memberships.
5. Replay idempotent commands, block duplicates/late events, and retain audits.
6. Verify SSO, SCIM, application-local roles, PAM, sessions/tokens, and data scope.
7. Reconcile departed personnel, privileged access, and conflicting roles before reopening traffic.
8. Document root cause, preventive measures, and decision on retrying cutover.

Not every action reverses cleanly: revoked tokens/secrets, deleted roles, merged accounts, shared data, or changed group SIDs may need dedicated recovery. Test limits in the pilot.

### 21.2. Example of permission resurrection risk

10:00 snapshot shows Lan in the Finance group; 10:30 Lan transfers to Procurement and Finance access is removed; 11:00 rolling back to the 10:00 snapshot would violate policy by re-granting Finance.

The solution is reapplying the **10:30 mover event and currently approved entitlements** during recovery. The same applies to leavers and expired contractors.

## 22. Case study: consolidating AD groups into CRM SaaS roles

Suppose an organization has **1,200 employees**, **100 contractors**, two AD domains, and CRM-Legacy. The project migrates to a new directory/IdP and CRM SaaS. Numbers in this case study are illustrative, not benchmarks.

### 22.1. Inventory and findings

- 280 security groups, including 35 nested groups;
- 20 groups lacking clear owners, requiring review;
- 18 groups carrying CRM access, plus several directly granted app roles;
- A new **SalesManager** role allowing tenant-wide record viewing, whereas the old Sales-HCM group only read HCM records;
- Several contractors in project groups via guest accounts, with expiries managed in the contract source;
- 6 bots connecting to CRM via dedicated API credentials.

### 22.2. Mapping decisions

The app owner and IAM confirm:

1. `GG_Sales_HCM` → `TeamReader`/`TeamEditor` with `teamId=HCM`, avoiding tenant-wide `SalesManager`.
2. `GG_CRM_Export` → separate `ExportTeamData` role; old direct export grants require fresh approval.
3. `GG_Fin_Approver` → `FinanceApprover` with threshold and SoD, not merged with Requester.
4. Distribution lists are not mapped to security roles.
5. Ownerless groups are quarantined; unused groups are retired per actual dependencies.
6. Bots get owners and job-scoped APIs, never added to global admin groups.

### 22.3. Pilot and two discovered defects

**Defect 1 — Nested group:** A group was nested inside `CRM_Readers` in AD, yet the new IdP sent only direct memberships. Valid users lacked CRM access. The team implemented controlled effective-membership calculation in IAM and provisioned target memberships per the approved contract, then tested membership removal.

**Defect 2 — Mid-cutover mover:** Employee Minh transferred from team HCM to Hanoi after the snapshot. An old group import job still assigned `TeamEditor` HCM. The system was fixed to reconcile desired membership from the latest JML events prior to granting access, removing HCM and granting Hanoi scope if valid.

### 22.4. Permission testing and acceptance

Reviewers verify:

- Sales-HCM staff read HCM customers and are denied Hanoi records;
- FinanceApprovers cannot self-approve transactions they created;
- Leavers are blocked at IdP, CRM, and legacy APIs within SLA;
- Expired contractors lose project groups;
- Bots continue running with approved scopes while old tokens are revoked;
- Ownerless privileged groups do not auto-provision target roles;
- Mapping tables, decisions, and audits per cohort are traceable.

Only after reconciliation and access reviews pass does the organization stop old connectors and retire unused groups/trusts.

**Takeaway:** Group/role mapping succeeds when **the right subject holds the right permissions on the right resources at the right time**, obsolete permissions are revoked even inside applications, privileged conflicts are controlled, and the entire process has evidence for reconciliation, auditing, and recovery.

## 23. Acceptance test suite

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | Source and target groups share name yet differ in scope | No default mapping; owner approves by permissions |
| T02 | Group renamed while keeping source ID | Does not create new group or misassign |
| T03 | Two tenants have identically named groups | Mapping separates namespace/tenant |
| T04 | User changes email | Links to right canonical identity; no lost membership |
| T05 | User has separate regular and admin accounts | Never merges privileged roles into regular account |
| T06 | Two-level nested group | Accurate effective membership |
| T07 | Group has cycle | No infinite loop; handled per policy |
| T08 | Target lacks nested group support | Controlled flattening; revokes properly when source membership drops |
| T09 | Dynamic group with missing attribute | Does not grant broad role; raises alert |
| T10 | Distribution list named like security group | Grants zero application roles |
| T11 | 1 group → many roles mapping | Grants only needed roles with proper scope |
| T12 | Many groups → 1 role | Does not break SoD or widen permissions |
| T13 | New role shares name yet is broader | Blocked until restricted/approved |
| T14 | FinanceRequester and Approver conflict | SoD blocked or handled per policy |
| T15 | Admin/PAM group | Has approval, MFA, owner, and audit |
| T16 | SCIM `Group.members` uses target user IDs | Updates right members, not old IDs |
| T17 | SCIM PATCH removes one member | Does not replace full membership list |
| T18 | Duplicate event or retry | Idempotent; no duplicate groups/grants |
| T19 | Mover event arrives after leaver | Does not resurrect account/permissions |
| T20 | Joiner prior to effective date | Does not activate roles prematurely |
| T21 | Mover changes department | Grants new, revokes old and direct grants |
| T22 | Leaver during coexistence | Loses access in old/new apps and tokens within SLA |
| T23 | Contractor expires | Membership removed per authoritative contract source |
| T24 | Rejoiner | Does not auto-restore unjustified old roles |
| T25 | Empty source batch due to error | No mass revoke; held for verification |
| T26 | Abnormal bulk group additions | Guardrail hold, security review |
| T27 | Excessive or missing group claims | App uses supported mechanism; does not skip validation |
| T28 | Old token retains role claims | Revoked/expired per design and SLA |
| T29 | App has direct grants outside SCIM | Reconciliation detects and resolves |
| T30 | Service account owner leaves | Owner handed over; scope/credentials reviewed |
| T31 | Account has right group yet API opens out-of-team records | Negative authorization detects and blocks |
| T32 | Rollback after mover/leaver events | Does not restore validly revoked permissions |
| T33 | Reconciling access from multiple grant paths | Revokes access only when no valid justification remains |
| T34 | Source and target have different role mapping versions | Audit clearly shows decisions and diffs |
| T35 | SCIM provider returns success yet app hasn't applied role | Reconciliation detects lag/error and tickets |

Record evidence per case: **expected/actual result, cohort, tenant, test identity, app resource, mapping/policy version, timestamp, event/correlation ID, owner, exceptions, and remediation**. Never treat a "login OK" test as permission acceptance.

## 24. Pre- and post-go-live checklist

### Pre-cutover

- [ ] Inventoried groups, roles, permissions, owners, tenants, and group types.
- [ ] Verified account/identity crosswalk; no matching solely by name/email.
- [ ] Mapping contracts defined by action, resource, scope, and rule version.
- [ ] Listed nested/dynamic groups, ownerless groups, and special groups.
- [ ] Owners approved privileged/SoD mappings and record-level permissions.
- [ ] Single writers, dependency graph, guardrails, dry-run, and audits ready.
- [ ] Tested JML, SCIM, SSO/claims, app-local roles, PAM, and service identities.
- [ ] Positive/negative authorization tests run for critical applications.
- [ ] Snapshots, delta replay, cutover/rollback runbooks, and incident on-call ready.
- [ ] Go/no-go thresholds grounded in baseline and risk tier.

### Post-cutover

- [ ] Target memberships/entitlements reconciled against desired state.
- [ ] No unapproved privileged roles or SoD violations introduced.
- [ ] Leavers, movers, contractors, and rejoiners meeting SLAs and policies.
- [ ] App-local direct grants, tokens/sessions, and non-SSO access reviewed.
- [ ] Service accounts, bots, and guests have valid owners and expiry/reviews.
- [ ] Tickets/owners/deadlines assigned for all open exceptions.
- [ ] Unused old trusts, credentials, connectors, and groups retired on schedule.
- [ ] Mappings, approvals, audits, and test evidence retained per policy.

## 25. Mistakes to avoid

**Renaming a group and assuming equivalence:** target roles may grant broader access. Compare `(action, resource, scope)` and test denied permissions.

**Copying only direct memberships:** misses nested/dynamic memberships or breaks needed access. Compute the effective graph under control.

**Copying all groups including distribution lists:** increases risk of out-of-policy grants. Classify groups by purpose and owner.

**Merging multiple roles into one powerful role:** can break SoD or widen data access. Review permission by permission.

**Using group names or emails as keys:** easily collide/change across domains/tenants. Use IDs in exact namespaces and canonical identities.

**Assuming IdP group membership means app permissions updated:** direct grants, tokens, and app-local roles have separate lifecycles. Reconcile actual state.

**Only adding new roles for movers:** transferees accumulate old access. Recompute desired state and test revocation.

**Treating incomplete batches as commands to wipe all memberships:** faulty sources can trigger mass deprovisioning. Distinguish full snapshots from partial updates and set guardrails.

**Neglecting privileged groups and service accounts:** excess admin roles or ownerless bots linger long-term. Use PAM/IGA, owners, approvals, and expiries.

**Rolling back a verbatim snapshot:** can reactivate leavers or grant old roles. Replay latest JML events and audit.

## 26. Self-check questions

1. How do group, role, permission, and entitlement differ?
2. Why are identically named groups across two tenants insufficient evidence for automatic mapping?
3. A `SalesManager` role in the new app is broader than in the old app; what must you compare to catch it?
4. When migrating nested groups to an IdP lacking nested membership support, what must you do?
5. Why should distribution lists not be automatically converted into security roles?
6. How can SoD be broken when mapping multiple roles into one new role?
7. Why can SCIM `Group.members.value` not take old AD SIDs directly?
8. An employee transfers from Sales to Finance: which permission paths must be revoked?
9. When a departed user retains refresh tokens or direct app roles, why is disabling in the IdP insufficient?
10. How does an empty source batch affect memberships, and how do you protect against it?
11. How do you prove a user is denied reading out-of-team records post-migration?
12. Should bot roles be governed the same way as human user roles?
13. Why do you need mapping version, policy version, and event version simultaneously?
14. Which state must a rollback after a mover/leaver rely on?
15. When one permission is granted via two groups, does removing one membership automatically remove that permission?

**Hints:** Focus on identity continuity, authoritative sources, group topology, permissions by behavior and scope, desired/actual reconciliation, JML effective time, tokens/sessions, and auditing.

## 27. Glossary and foundational references

| Term | Explanation |
|---|---|
| **Group / membership** | Subject collection / member relationship |
| **Nested/dynamic group** | Group inside another group / group whose membership derives from rules |
| **Role / permission** | Role / allowed action |
| **Entitlement** | Permission assigned to a principal in a target system |
| **RBAC / ABAC** | Role-Based / Attribute-Based Access Control |
| **SoD** | Separation of Duties: preventing conflicting permission combinations |
| **IAM / IGA / PAM** | Identity & Access Management / Identity Governance / Privileged Access Management |
| **IdP / SSO / MFA** | Identity Provider / Single Sign-On / Multi-Factor Authentication |
| **SCIM** | Protocol for provisioning User/Group resources |
| **JML** | Joiner–Mover–Leaver: joining, transferring, and leaving an organization |
| **Canonical identity** | Stable subject identifier key |
| **Effective access** | Actual permissions after applying relevant conditions |
| **Source of authority** | Source authorized to confirm state/decisions |
| **Single writer** | Single party authorized to write a class of data/permissions |
| **Reconciliation / drift** | Comparing expected state against actual divergence |
| **Coexistence / cutover / rollback** | Parallel existence / official switchover / controlled recovery |
| **Idempotency** | Re-running an operation creates no unintended repeated side effects |

References for practical design:

- **RFC 7643 — SCIM Core Schema:** User/Group, members, `externalId`, attributes, and schema properties.
- **RFC 7644 — SCIM Protocol:** create, PATCH, search, delete, and service provider interactions.
- **OpenID Connect Core 1.0:** issuer/subject, ID tokens, and account identification in federation.
- **SAML 2.0 Core and Bindings (OASIS):** NameID, assertions, and attribute statements.
- **NIST SP 800-53:** least privilege, access control, auditing, and entitlement management principles.
- **Official documentation of directories, IdPs, IGA, PAM, and target apps:** group IDs, nested/dynamic memberships, role claims, SCIM support, direct grants, APIs, session/token revocation, and product-specific limits.

**Decisive criterion:** Group and role mapping succeeds only when **the right subject holds the right permissions on the right resources at the right time**, obsolete permissions are revoked even inside applications, privileged conflicts are controlled, and the entire process has evidence for reconciliation, auditing, and recovery.
