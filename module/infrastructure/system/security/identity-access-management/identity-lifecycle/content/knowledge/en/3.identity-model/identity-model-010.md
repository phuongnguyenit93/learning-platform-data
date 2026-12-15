# Identity Relationship: Relationships Between Identities and Entities in IAM

## 1. What Is an Identity Relationship?

In **Identity and Access Management (IAM)**, an *identity relationship* is a **business- or security-meaningful link between an identity and a person, account, organization, group, role, resource, or another identity**. These links enable systems to answer not only "who is this?" but also "whom does this identity represent, within what scope, under whose accountability, where are its accounts, and why was access granted?"

For example, an engineer may simultaneously hold these relationships:

- **Is the identity of** an employee with a specific worker ID.
- **Belongs to** the Engineering department and **is assigned to** Project Atlas.
- **Reports to** the engineering team lead.
- **Links to** accounts in the Identity Provider (IdP), source code platform, and cloud platform.
- **Is a member of** group `atlas-developers`, which **is assigned** read access to the Atlas repository.
- **Owns / is accountable for** a service account running deployment pipelines.

A single team-transfer event can change multiple relationships simultaneously. IAM must recognize which relationships remain valid, which must be created or revoked, and whether those changes have actually taken effect in target systems.

**Key distinction:** a relationship in the data model **does not automatically become an access permission**. For example, "A manages B" describes organizational structure; A can view B's sensitive data only if a corresponding authorization policy permits it. Similarly, "X owns resource Y" may represent approval accountability without inherently allowing X to read all data inside Y.

## 2. Entities Commonly Appearing in the Model

| Entity | Meaning | Example |
| --- | --- | --- |
| **Person** | Real-world individual who may hold multiple work relationships | Employee Lan, contractor Minh |
| **Identity** | IAM-managed digital identity record with identifier and status | `identity:lan-482` |
| **Account** | Actual account in a system or application; can map to an identity | `lan@corp.example`, Git account |
| **Organization / Department / Project** | Organizational unit or work scope | Engineering Dept, Project Atlas |
| **Group** | Collection of identities/accounts for management or authorization | `atlas-developers` |
| **Role** | Bundle of responsibilities or job-based usage permissions | `ProjectReader`, `BillingApprover` |
| **Entitlement** | Specific permission in a system, granted directly or via roles/groups | `repo:atlas:read` |
| **Resource** | Object protected by access controls | Atlas repository, data bucket, API |
| **Service / Workload identity** | Identity used by a service or automated task | `deploy-bot-atlas` |

In practice, **person**, **identity**, and **account** do not always have a one-to-one relationship:

- One person may have an employee identity and a partner identity governed under two distinct contractual relationships.
- One identity may link to multiple application accounts; each account has its own local identifier.
- An app may lack reliable account linking; verify before claiming two records belong to the same individual.
- A workload identity need not correspond to a human login, yet must have an **accountable owner** and clear lifecycle status.

Exact models vary by organization and IAM product. What matters is **explicitly defining every entity type, relationship type, and governance rule**.

## 3. Types of Relationships to Manage

| Relationship | Meaning | What Is It Used For? |
| --- | --- | --- |
| `represents` — identity represents person | Links digital record to real individual | Verifying identity provenance, handling duplicates |
| `has_account` — identity links account | Maps central identity to application account | Provisioning, updating, and disabling exact accounts |
| `member_of` — belongs to group | Identity or account participates in a group | Distributing rights, coordinating access governance |
| `assigned_to` — assigned to scope | Person/identity participates in dept, project, tenant | Determining eligibility to grant and retain rights |
| `reports_to` — reports to manager | Organizational reporting relationship | Routing approval requests, identifying contacts |
| `has_role` — holds role | Job-assigned role | Applying RBAC and justifying access grants |
| `grants` / `permits` — maps to entitlement | Role/group/policy leads to specific permission | Determining effective permission scope |
| `owns` — owns, accountable for | Individual/team responsible for resource or machine identity | Approving, reviewing, revoking when unneeded |
| `delegated_to` — delegated | One subject authorizes another to perform defined tasks | Controlling scope, duration, and action attribution |

Never conflate relationships. **"Manages," "owns," "approved," "is granted permissions,"** and **"actually signed in"** carry different meanings. Each relationship must have its own trusted source and usage rules.

### Conceptual Model

The following diagram shows **common link paths**, without imposing fixed cardinalities on specific products:

~~~mermaid
flowchart LR
    P["Person<br/>Human"] -->|"represented by"| I["Identity<br/>Digital identity"]
    I -->|"links to"| A["Account<br/>Application account"]
    I -->|"member of"| G["Group<br/>Group"]
    I -->|"assigned to"| O["Department / Project<br/>Unit, project"]
    I -->|"assigned"| R["Role<br/>Role"]
    G -->|"may map to"| R
    R -->|"includes"| E["Entitlement<br/>Specific permission"]
    E -->|"applies to"| T["Resource<br/>Resource"]
    I -.->|"governs"| W["Workload identity<br/>Service identity"]
    W -->|"uses granted rights"| T
~~~

This diagram shows that **business relationships** (e.g., project assignment), **account provisioning relationships**, and **authorization relationships** must connect while remaining semantically distinct. Merely having an edge in the diagram is insufficient to conclude an access allow decision.

## 4. Relationships Have Attributes and Lifecycles

An identity relationship should be stored as verifiable data rather than a free-form label. Useful attributes include:

| Attribute | Question to Answer |
| --- | --- |
| **Subject, predicate, object** | Who/what has what relationship with whom/what? |
| **Stable IDs and tenant scope** | Where are both endpoints uniquely identified? |
| **Creation source and basis** | Did the link come from HR, project system, approved request, or technical sync? |
| **Status** | Pending, approved, active, expired, or revoked? |
| **Effective window** | When does it start, and is there an end date? |
| **Custodian/approver** | Who has authority to confirm and review the relationship? |
| **Change trail** | Who or what process modified the relationship and why? |

Illustrative record for a project relationship, not a standard config of any specific IAM product:

~~~json
{
  "relationshipId": "rel-3921",
  "subject": { "type": "identity", "id": "id-lan-482" },
  "relation": "assigned_to",
  "object": { "type": "project", "id": "project-atlas" },
  "tenantId": "tenant-main",
  "source": "project-assignment-system",
  "validFrom": "2026-11-01T00:00:00Z",
  "validUntil": "2026-12-31T23:59:59Z",
  "state": "active",
  "approvalReference": "approval-725"
}
~~~

IAM can infer from this relationship that Lan **is eligible to be considered** for Project Atlas permissions. Actual access takes effect only when authorization policies, security conditions, and application enforcement all allow it.

For time-bound relationships, clearly define **effective timestamp** vs. **event-recording timestamp**. For instance, HR records on Nov 15 that a transfer takes effect on Nov 18; access must change at the approved effective date. Systems must agree on timezone handling, renewals, cancellations, and historical records.

## 5. Authoritative Sources for Each Relationship

Not every application is authoritative for every relationship type. An organization can designate **authoritative sources** as follows:

| Relationship Type | Potential Authoritative Source | Data Consumers |
| --- | --- | --- |
| Active employment/contract status | HR or partner management system | IAM, IdP |
| Department membership and direct manager | HR or org chart system | IAM, access approvals |
| Project participation and duration | Organization-designated project management system | IAM, project authorization tools |
| Identity-to-app-account link | IAM/IdP combined with target provisioning records | Provisioning and deprovisioning workflows |
| Group membership, roles, entitlements | Access governance platform with resource/app owners | IdP, applications, gateways |
| Resource ownership | Asset catalog and resource owners | Access reviews, approvals |
| Workload ownership by app/ops team | Service catalog, app platform, or workload manager | IAM, key and service account management |

Synchronization rules should define **which source has write authority**, which systems only consume, which fields auto-update, and how conflicts resolve. If HR says an employee left while an app account stays active, prioritize the authoritative employment source and trigger revocation rather than treating the app record as proof the person is still permitted access.

### Account Linking (Identity Correlation)

To revoke the right accounts, IAM must connect central identities to local accounts. This is called **identity correlation** or *account linking*.

- Prefer **stable identifiers** governed by trusted sources, such as an immutable employee ID within policy scope, verified external IDs, or links captured during tracked provisioning workflows.
- Never auto-merge solely on **matching display names** or **matching emails**: emails change, get recycled, or are shared in certain environments.
- When two accounts appear suspicious or links conflict, require verification and approval before merging. Mis-merging can hand one person's resources to another.
- If a person holds multiple contracts, multi-tenant identities, or returns as a rehire, apply dedicated rules so prior engagement permissions are not mistakenly inherited.
- Maintain bidirectional mapping: from identity find linked accounts, and from an account trace back to its identity/owner; accounts lacking a valid subject must be flagged for review.

## 6. Identity Relationships in Joiner–Mover–Leaver

The **Joiner–Mover–Leaver (JML)** model describes the lifecycle from verification, account creation, and authorization to role changes and access termination. Governing **relationships** prevents under-provisioning and residual access.

| Stage | Relationships Created / Modified | Actions to Verify |
| --- | --- | --- |
| **Joiner — onboarding** | `person → identity`, `identity → account`, department/project/manager links, and baseline groups/roles | Verify identity, create accurate accounts, grant rights per approved roles/assignments |
| **Mover — role change** | Update `assigned_to`, `reports_to`, `member_of`, `has_role`; possibly transfer workload ownership | Compute diff between old and new rights; revoke invalid links; approve and grant new links |
| **Leaver — departure** | Terminate employment relationship, identity status, account and entitlement links | Disable/revoke accounts and rights at target systems; address sessions, tokens, direct grants, resource ownership |

### Joiner

Before creating accounts, IAM requires a trusted relationship between the newcomer and the organization. Relationships like department, manager, project, or contract type drive initial provisioning. For example, a three-week contractor should not receive indefinite permissions merely by sharing a "developer" label with full-time staff.

### Mover

When an identity changes projects, the system must distinguish:

1. **Old relationships that must end:** former project membership, old access groups, specialized roles/scopes.
2. **New relationships to establish:** new project, new manager, new groups or entitlements.
3. **Relationships that may remain:** baseline login account, shared system access if still needed by the new role.
4. **Temporary handover relationships:** explicit approving owner, defined scope, and expiration timestamp.

Simply **adding new groups** without handling old relationships causes *privilege accumulation*—excess residual access piling up across transfers.

### Leaver

When someone leaves the organization, traverse from person/identity to all accounts, groups, roles, entitlements, local app rights, and resource ownerships. Locking an IdP account does not guarantee all paths are cut: unlinked local accounts, active sessions, API tokens, or service keys may persist. Workload/resource **ownership** relationships must also transfer to a new custodian before fully closing the identity.

## 7. How Relationships Support RBAC, ABAC, and ReBAC

**RBAC (Role-Based Access Control)** uses relationships among identity, role, and entitlement: users receive roles, and roles permit actions on defined resources.

**ABAC (Attribute-Based Access Control)** evaluates attributes of the identity, resource, and environment. Project assignment relationships can populate an `assignedProjectIds` attribute while the resource holds `projectId`; the system allows access only when values match and other conditions pass.

**ReBAC (Relationship-Based Access Control)** traverses graph relationships directly, such as "is an active member of the project owning this document" or "was delegated read rights by an authorized owner." This fits well when permissions depend heavily on projects, groups, owners, or sharing structures. However, whether the system supports ReBAC and how relationships are traversed must be explicitly designed.

Illustrative **pseudocode** policy, unbound to any specific product:

~~~text
allow(identity, "read", resource) IF
    identity.status == "active"
    AND relation(identity, "assigned_to", resource.project).is_active
    AND (
         relation(identity, "has_role", "ProjectReader").is_active
         OR relation(identity, "member_of", "project-readers").is_active
    )
    AND identity.tenant_id == resource.tenant_id
    AND no_higher_priority_deny_rule(identity, resource)
ELSE deny
~~~

Being "a member of a group" does not itself specify **exact permissions** until you know which entitlements that group maps to. Similarly, someone may "own a resource" for approving requests while read/write access still depends on the resource's policy.

**Effective permissions** can arise through multiple paths: direct roles, nested groups, inherited roles, app ACLs, or temporary delegation. When revoking one relationship, IAM must check whether another path still preserves access.

## 8. Impact of IdP, SSO, and SCIM on Relationships

The **IdP (Identity Provider)** holds and verifies identities, statuses, groups, or related attributes. **SSO (Single Sign-On)** unifies sign-in and passes claims/tokens to apps. **SCIM (System for Cross-domain Identity Management)** is commonly used to sync account and group lifecycles to supporting applications.

Illustrative operational sequence:

~~~mermaid
sequenceDiagram
    participant HR as HR / Project System
    participant IAM as IAM governance
    participant IdP as IdP
    participant App as Target Application
    HR->>IAM: Confirm transfer from Project Atlas to Nova
    IAM->>IAM: Evaluate old/new relationships and effective rights
    IAM->>IdP: Update approved attributes and groups
    IdP->>App: Sync users/groups via SCIM if supported
    App-->>IAM: Provisioning / deprovisioning results
    IAM->>App: Reconcile groups, ACLs, and actual permissions
    App-->>IAM: Verified effective permission state
~~~

SSO tells apps who is signing in, but **does not replace resource-level permission checks**. SCIM can transmit groups and accounts, yet not every app supports syncing all local entitlements via SCIM. When the IdP changes status or groups, apps may still experience sync lag, active tokens, or local caches; check and handle per system capability.

## 9. Relationships for Machine Identities, Privileged Accounts, and Delegation

### Workload / Service Identity

An automated service needs different relationships than employees:

- `workload_identity → owned_by → team/person`: who approves, monitors, and revokes it.
- `workload_identity → deployed_as → application/environment`: which app and environment it runs in.
- `workload_identity → has_entitlement → resource`: which APIs, buckets, secrets, or databases it may access.
- `workload_identity → lifecycle_of → workload`: identities or credentials must expire when the workload stops operating.

Avoid using an individual's account as a fixed service account. When that person transfers or leaves, administration and revocation become difficult, especially if credentials are embedded in automation.

### Privileged Accounts

One person may have both a standard account and a dedicated administrative account. Models should link both to the same **accountable subject** without merging permissions: the privileged account carries stronger authentication conditions, is used only when needed, and undergoes separate monitoring. The link supports auditing "who performed the action," while privilege scope stays confined to the privileged account.

### Delegation Relationships

For example, Manager A delegates approval of certain requests to B while on leave. Delegation relationships must explicitly specify **subject, action, scope, duration, grantor, and grantee**. Never infer that B receives all of A's data permissions. When the duration expires or A loses the underlying right, evaluate and terminate derived rights.

## 10. End-to-End Example: An Employee Changing Projects

Suppose Lan transfers from Atlas to Nova on Nov 18. Before the move:

| Current Relationship | Value |
| --- | --- |
| `represents` | Lan's identity linked to verified employee record |
| `has_account` | IdP account and source-code app account |
| `assigned_to` | Project Atlas |
| `member_of` | Group `atlas-dev` |
| `has_role` | `Developer` role within Atlas scope |
| `owns` | Co-owns Atlas reporting bot administration with ops team |

A sound process must:

1. Record the project transfer event from the authoritative source with **effective timestamp**.
2. End `assigned_to → Atlas` and assign `assigned_to → Nova`.
3. Re-evaluate `atlas-dev` and permissions on Atlas repos, dashboards, and secrets; retain handover access only with approval and expiration.
4. Grant Nova group/role and entitlement links per policy after required approvals.
5. Transfer **Atlas bot ownership** to an accountable person or team; do not automatically delete the bot just because Lan changed projects.
6. Sync changes to the IdP and apps, reconcile actual permissions, and record audit trails.

If Atlas access persists even after Lan leaves `atlas-dev`, inspect alternate grant paths: nested groups, direct share ACLs, unsynced app roles, or unexpired tokens. **Removing one relationship edge does not always sever every path to a resource.**

## 11. Quality Controls and Detecting Anomalous Relationships

Operational conditions requiring continuous monitoring:

| Check | Why Is It Necessary? | Example Incident |
| --- | --- | --- |
| **Referential integrity** | Links must point to real entities in the right tenant | Membership pointing to a deleted group |
| **Unique IDs and accurate linking** | Prevent merging two people or mis-assigning accounts | Old email reassigned to a newcomer |
| **Authoritative source** | Prevent local data from overriding HR records | App retains "active" after HR marks terminated |
| **Time validity** | Temporary links must expire automatically | Contractor stays on project after contract ends |
| **Owners and approvers** | Someone can justify why the link exists | Service account with no owner |
| **Effective permissions** | Catch multiple access paths | Primary group removed while direct share ACL remains |
| **Tenant / org boundaries** | Prevent links crossing data boundaries | Account in tenant A wrongly linked to identity in tenant B |
| **Execution and revocation lag** | Verify changes reached target systems | SCIM update succeeded while old session keeps accessing |

Reference operational metrics:

- Count of accounts or service identities **unlinked to any valid subject/owner**.
- Count of authorization links **expired yet still effective**.
- Count of departed identities retaining active accounts or entitlements.
- Latency from Joiner/Mover/Leaver event until changes reflect in **effective permissions at target systems**.
- Percentage of sensitive accesses traceable to source, work relationship, approval request, and resource owner.

No single fixed threshold suits every system. Organizations must set thresholds and priorities by resource sensitivity, audit requirements, and operational traits.

### Common Modeling Mistakes

**Confusing identity with account.** Deleting one username in the IdP while missing accounts in other apps. Govern identity–account mappings and inspect all linked accounts.

**Mechanically inferring permissions from business relationships.** For example, assuming "is manager" means ability to read all HR files. Require explicit policies covering actions, resources, conditions, and approvals.

**Storing relationships without history.** Inability to explain why a user held access at a past point in time. Keep timestamps, sources, approvers, and change history.

**Failing to re-evaluate on Mover.** Old groups and roles linger alongside new ones. Compute entitlement diffs and revoke unjustified rights.

**Equating desired data with actual data.** Relationships changed in IAM while apps remain unsynced or retain cached state/tokens. Reconcile effective rights, verify revocation, and handle sync errors.

## 12. Self-Check Exercise

**Scenario:** Minh is a contractor on Project Alpha. Minh holds an IdP account, a source-code tool account, belongs to `alpha-readers`, and can view the Alpha repository. After the contract ends, the IdP account is disabled, yet app access tokens keep working.

Determine:

1. **Which relationships existed?** At minimum: contractor–organization, person–identity, identity–account, identity–project, identity–group, and group/role–entitlement–resource.
2. **Which relationships must end?** Contract/assignment links, related memberships, and entitlements must be evaluated for revocation per policy; target accounts and sessions/tokens must be handled at target systems.
3. **Why is locking the IdP insufficient?** The IdP manages centralized authentication, yet apps may accept still-valid tokens or retain other local access paths.
4. **What evidence closes the request?** Identity status, linked accounts, effective app rights, deactivation/token-revocation outcomes within supported scope, and revocation confirmation logs.

## 13. Summary

**Identity relationship** is the foundation linking **humans or workloads to digital identities, accounts, organizational structures, groups, roles, permissions, and resources**. Sound models capture each relationship's exact semantics, use stable identifiers, and enforce trusted sources, owners, durations, and change trails. Under **Joiner–Mover–Leaver** IAM, these relationships are created, updated, and revoked alongside work changes; **IdP, SSO, and SCIM** handle authentication and syncing, while **RBAC/ABAC/ReBAC and target-system controls** enforce actual access. Auditing relationships alongside effective permissions uncovers orphan accounts, accumulated rights, and residual access.
