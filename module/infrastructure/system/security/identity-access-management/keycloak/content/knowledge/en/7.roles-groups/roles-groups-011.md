# Avoiding Turning Group Structure into an Unmanageable Authorization Model

Groups help Keycloak manage users, role mappings, and shared attributes. Yet a tidy-looking group tree does not automatically produce a manageable authorization model. When organizational structure, tenants, environments, applications, and individual exceptions are all crammed into one tree, permissions can propagate along paths administrators can no longer explain.

The warning sign is not merely having many groups. It is when operations teams cannot answer basic questions: **why does this person have this permission, who can grant that permission, who is affected by a change here, and how is it revoked**.

This lesson guides you on keeping groups in their proper role in a centralized identity platform, recognizing anti-patterns, and refactoring an overly complex model. Examples apply generally to web applications, APIs, OIDC/SAML flows, and multi-tenant systems.

## 1. Groups Are an Organization and Assignment Tool, Not the Entire Authorization Engine

Four concepts must be kept separate:

| Concept | Responsibility | Example |
|---|---|---|
| Group | Collect users and centralize shared settings | Accounting group or approvers group |
| Role | Represent a defined capability or responsibility | `billing-api:invoice.approve` |
| Data scope | Identify the set of resources permitted to act on | Tenant A's invoices |
| Business condition | Decide whether the action may run under current circumstances | Do not approve an invoice created by oneself |

Someone in an approvers group can receive the approval role. The backend still must check that the invoice belongs to an allowed tenant, is awaiting approval, and was not created by that same person.

If every condition is encoded into group names, the model can turn into:

```text
/tenant-a/finance/senior/approvers/not-own-invoice/below-limit/prod
```

This name cannot enforce whether the user is approving their own invoice or whether the current amount exceeds a limit. Conditions depending on resources and request-time state must be checked at the decision point.

A manageable architecture usually has a clear chain of responsibility:

```text
Organizational source / access request workflow
    -> governed membership
    -> effective roles of identity
    -> permissions emitted for appropriate client
    -> API checks permissions, tenant, and business conditions
```

Each layer needs a clear data source and owner. Do not let a single group name serve as an explanation for the entire chain.

## 2. Understand the Consequences of Inheritance and Multiple Memberships

In Keycloak, a user can receive roles from groups they join and parent groups, while also receiving permissions through other groups, composites, or direct assignments.

The mental model is set union:

```text
effective roles
  = direct roles
    ∪ roles from memberships
    ∪ roles from ancestors of those groups
    ∪ component roles of relevant composites
```

Therefore:

- Adding a permission to a parent group can affect the entire subtree below.
- Users belonging to multiple branches can receive the union of permissions across branches.
- Leaving one group does not guarantee losing a permission if another source still grants the same role.
- Group names like `read-only` or `blocked` do not by default negate received permissions.

### Example of a Reasonably Named Tree with Wrong Permissions

```text
/finance
  role: invoice.approve
  ├── approvers
  └── read-only
```

Users in `read-only` can still inherit `invoice.approve` from `finance`. Omitting the approval role on the subgroup is not a deny command.

The fix is not renaming the subgroup to `really-read-only`. Sensitive permissions must be moved down to the right permission-granting group or enforcement policies adjusted accordingly.

## 3. First Anti-Pattern: Treating the Org Chart as the API Contract

Organizational charts change with mergers, department splits, and title adjustments. API responsibilities are usually much more stable around business domains.

If a backend checks directly:

```text
user belongs to /company/region-south/finance/team-2
```

then a single rename or parent move can drop permissions, grant wrong permissions, or force edits across multiple applications. Application teams also have to know organizational details outside their responsibility.

A cleaner design approach is:

```text
Organizational group or permission group
  -> billing-api:invoice.approve

Billing API
  -> checks invoice.approve in billing-api namespace
```

That way, the organization can change how memberships are managed while keeping the API's permission contract stable.

Not every case of reading groups directly is wrong. An application can deliberately choose membership as an authorization contract if semantics are stable, ownership is clear, data is verified, and changes are governed. The problem is letting that dependency form accidentally via a convenient path string.

## 4. Second Anti-Pattern: Creating a Group for Every Combination

Suppose an organization has:

- Multiple tenants.
- Multiple applications.
- Multiple operating regions.
- Multiple responsibility tiers.
- Multiple environments.

If a separate group is created for each combination, group counts can grow as the product of dimensions:

```text
potential combinations
  = tenants × applications × regions × responsibilities × environments
```

Not every combination needs to exist, yet this design still easily spawns floods of near-identical groups with unclear owners and difficult revocation.

Example:

```text
/tenant-a/billing/apac/prod/readers
/tenant-a/billing/apac/prod/approvers
/tenant-a/billing/emea/prod/readers
/tenant-b/billing/apac/prod/readers
...
```

Examine whether each dimension is genuinely a membership relationship requiring administration. You can:

- Use roles for application capabilities.
- Use separately governed tenant data for access scope.
- Use attributes or business data sources for regions.
- Separate environments with realms/deployments and appropriate configuration.
- Create permission groups only when there is a clear set of people and a clear governance workflow.

Do not replace a group explosion with a role explosion. If you merely move all combination names into roles without analyzing semantics, the complexity remains.

## 5. Third Anti-Pattern: Placing Broad Permissions on High-Level Nodes

Nodes such as `/company`, `/employees`, or `/tenants` usually have large member counts through branches below them. Placing sensitive roles here creates a wide blast radius.

Example:

```text
/company
  role: billing-api:invoice.export
  ├── finance
  ├── operations
  └── interns
```

Export permission can spread to people with no business need. This is especially dangerous when a high-level node is used as a default group or receives members from HR sync.

The principle to follow is: **assign at a parent only permissions genuinely appropriate for every principal across the entire subtree**. Nodes used solely for organization may carry no roles at all.

Before adding a role to a parent, know:

1. All affected subgroups.
2. Users receiving permissions through each branch.
3. Component roles if the added role is a composite.
4. Clients that can emit that permission in tokens.
5. Rollback and revocation procedures if misprovisioning is discovered.

Do not rely on member counts displayed on a membership screen if that screen reflects only direct members. Affected people can also include members of subgroups.

## 6. Fourth Anti-Pattern: Using Groups as Deny Rules or Temporary States

Names like the following create a false sense of security:

```text
/no-admin
/blocked
/temporary-read-only
/no-export
```

Membership in these groups does not automatically strip roles granted elsewhere. Unless applications have explicit deny policies, group names are mere metadata.

Account states, access permissions, and temporary exceptions need proper mechanisms:

| Need | What must be designed |
|---|---|
| Block account login | Account state and appropriate authentication policies |
| Revoke a capability | Remove all relevant permission grant sources |
| Block an action in a situation | Policy at the enforcement point, with clear precedence |
| Time-bound permission | Grant, expiration, and verified revocation workflow |
| Contain an incident | Handle affected accounts, sessions, tokens, and applications |

Even when an account is disabled or membership removed, an API verifying JWTs locally can still accept unexpired old tokens without an appropriate supplementary revocation mechanism. Do not use a `blocked` group to replace revocation design.

## 7. Fifth Anti-Pattern: Treating Group Attribute Edits as Harmless

Attributes like `department_code` may be purely for display. Yet `tenant_id`, `data_region`, or `approval_limit` can become inputs to authorization decisions.

If applications trust these values, anyone permitted to edit attributes can indirectly alter permissions. Granting group administration permissions must therefore account for:

- Adding or removing members.
- Assigning and removing role mappings.
- Creating subgroups under a parent holding permissions.
- Editing attributes consumed by mappers or policies.
- Renaming or moving parents, changing paths and inheritance.

Do not assess administrative permissions solely by asking "can this person edit roles?". Someone adding members to a privileged group can also grant the permissions that group provides.

Attributes need a contract covering data source, cardinality, validation, and conflict behavior. A user belonging to multiple groups with different `tenant_id` values must not be handled by picking the first element at random.

## 8. A More Explainable Model

For organizations whose structure changes frequently, organizational groups and permission-granting groups can be separated:

```text
/org
├── finance
└── operations

/access
└── billing
    ├── invoice-readers
    ├── invoice-creators
    └── invoice-approvers
```

Example role mappings:

| Permission group | Granted roles |
|---|---|
| `/access/billing/invoice-readers` | `invoice.read` |
| `/access/billing/invoice-creators` | `invoice.read`, `invoice.create` |
| `/access/billing/invoice-approvers` | `invoice.read`, `invoice.approve` |

Roles in the table belong to client `billing-api`. Nodes `/access` and `/access/billing` are strictly organizational and carry no broad default permissions.

HR sources may determine someone belongs to `/org/finance`. Access request workflows determine whether that person belongs to the approvers group. The link between the two can be automated via explicit rules, rather than assuming everyone in Finance holds approval rights.

```mermaid
flowchart LR
    HR[Organizational source] --> O[Organizational groups]
    P[Access request and approval] --> G[Permission groups]
    O --> R[Governed provisioning rules]
    R --> G
    G --> K[Application roles]
    K --> T[Client-scoped tokens]
    T --> A[API checks permissions and data]
    D[Trusted tenant scope source] --> A
```

This is an architectural option, not a mandate to duplicate groups in every system. If an organizational tree is small, stable, and aligns genuinely with responsibilities, a simpler structure may fit. The criterion is explainability and change control.

## 9. Keep Tenants a Verifiable Boundary

A tree like:

```text
/tenants/tenant-a
/tenants/tenant-b
```

does not by itself create two isolated admin zones or two isolated data stores. Verify:

- Who may add users to each branch.
- Whether users may belong to multiple tenants.
- From which source tenant attributes originate.
- Which clients receive tenant information.
- By what mechanism the API filters resources.
- Whether administrators have direct API paths bypassing UI controls.

If using group paths in policies, matching must respect exact structure. Prefix `/tenant-a` must not accidentally match `/tenant-ab`. Renaming or moving parents must be treated as an integration contract change.

If strong administrative isolation is needed, evaluate a separate-realm model or appropriate tenant governance model. Do not use a group branch as an isolation guarantee when actual administrative permissions span the entire realm.

Tenant information sent by a browser is merely a selection or input data, not proof of authorized access by itself. The API must validate it against scopes granted from a trusted source.

## 10. Every Permission's Source Must Be Traceable

A report listing only final roles is insufficient for governance. For each sensitive role, the grant path should be identifiable.

Example internal report:

| User | Effective permission | Grant source | Owner | Reference |
|---|---|---|---|---|
| Lan | `billing-api:invoice.approve` | Approvers group | Finance Department | Approved request |
| Minh | `billing-api:invoice.export` | Direct assignment | Data owner | Time-bound exception |
| Hoa | `billing-api:invoice.read` | Subgroup, inherited from parent | Billing Team | Baseline permission policy |

Sources to consider include:

- Directly assigned roles.
- Direct group memberships.
- Roles on ancestors.
- Composite roles and their components.
- External synchronization sources.
- Hardcoded mappers or extensions able to emit permissions outside normal assignments.

Analysis tooling can model relationships as a graph:

```text
user -> membership -> group -> parent group -> role -> composite member
```

When explaining permissions in tokens, append client scopes, role scope mappings, and mappers. Effective permissions in Keycloak and permissions present in a specific token are two distinct outcomes.

Do not infer someone lacks a permission merely because one client's token omits that role. The person may receive the role in another flow or through another client.

## 11. Organize Governance by Owner and Grant Path

Each permission group needs an owner accountable for its meaning and membership. At minimum know:

```text
What is the group for?
Which roles are granted directly or through inheritance?
Who may request adding members?
Who approves?
Which source is authoritative?
Are there expiration and review cycles?
When the owner leaves the organization, how is responsibility transferred?
```

There is no need to turn every answer into a group attribute. These can be managed in a permission catalog or corresponding operational workflow, provided they link via stable, auditable identifiers.

### Separating Administrative Responsibilities

Someone editing organizational info does not necessarily need permission to grant financial permissions. Auditors do not need the ability to add themselves to privileged groups.

If using fine-grained admin permissions, verify actual scope on the deployed version and configuration. Do not assume group names or tree position automatically limit an administrator's privileges.

Also check broad permissions inherited from composites or other groups. A narrow administrative policy means little if the same account holds broad administrative permissions along another path.

### Sync Sources Must Be Treated as Permission Grant Paths

If groups come from LDAP or an HR system, administrators of that source can indirectly affect application permissions. Determine sync mode, latency, edit permissions, and how deleted data is handled.

A manual edit in Keycloak may be overwritten on the next sync. When the authoritative source is wrong, fix rules or source data via workflow rather than repeatedly patching memberships at the destination.

## 12. Signs a Model Is Losing Control

Warning signs worth investigating include:

- Many near-identical groups while nobody knows the difference.
- Parent nodes carrying permissions whose blast radius owners cannot predict.
- Frequent group edits to fix permission bugs without identifying root causes.
- People transferring departments retain both old and new groups unexpectedly.
- Exceptions named after individuals or `temp` with no expiration.
- APIs parsing multiple path prefixes to infer business behavior.
- Default groups accumulating sensitive permissions over time.
- Tokens carrying the entire org tree even though the client needs only a few capabilities.
- Administrators removing a mapping yet being unable to explain why the permission persists.

You can track the following metrics, evaluated in context:

| Metric | Operational value |
|---|---|
| Groups with no owner or unclear purpose | Find objects needing classification and review |
| Overdue direct exceptions | Detect unrevoked temporary permissions |
| Number of grant sources for a sensitive permission | Assess difficulty of explanation and revocation |
| Permissions added at high-level nodes | Track broad-impact changes |
| Drift between authoritative source and actual state | Detect configuration drift |
| Token size and group claim count | Detect unnecessary data or transport limits |
| Actual revocation latency | Measure end-to-end from data source to receiving API |

Do not aim for "as few groups as possible." Dumping everything into one `all-staff` group reduces group count while increasing risk. The goal is that every group has clear meaning, a managed source, and predictable consequences.

## 13. Refactoring the Group Tree Without Broadening Permissions

Refactoring must be based on effective permissions, not merely on a prettier new diagram.

### Step 1: Snapshot State and Identify Sources

Collect group structure, memberships, role mappings, composites, relevant attributes, sync sources, and permission-issuance configuration. The snapshot must suffice for comparison and rollback within the change scope.

Do not store tokens or unnecessary personal data in evidence packages. Read permissions for administrative info should also match the task.

### Step 2: Build Target Model and Permission Matrix

Define application roles, permission groups, and data scopes. For each old group, determine what replaces it or whether it remains for organizational purposes.

If an old group currently grants erroneous permissions, explicitly mark those permissions for revocation. Do not assume all current permissions should be preserved, as you might preserve bugs.

### Step 3: Compare by User and Action

Example:

| User | Before migration | Expected after | Assessment |
|---|---|---|---|
| Lan | Read, approve | Read, approve | Equivalent per requirements |
| Minh | Read, export due to bad inheritance | Read | Intentional revocation |
| Hoa | Read | Read, approve | Unintended expansion, must fix |

Compare deny cases as well: different tenant, self-approval, data export, admin permissions, and machine accounts.

### Step 4: Evaluate the New Configuration Before Using It to Allow Access

You can run comparison tooling or log decisions of the new model alongside the active one. New results serve only for evaluation until accepted under deployment procedures.

Do not deploy a naive OR ("old model allows or new model allows") and treat it as a safe migration. That turns effective permissions into the union of both models.

### Step 5: Migrate in Narrow Scopes

Roll out to one user group or one application first, with rollback capability. If temporarily keeping both old and new memberships to preserve access, calculate the combined permissions during transition and bound its duration.

Control concurrent changes on groups undergoing migration so data does not drift from comparison baselines. Emergency exceptions must still be logged and reconciled.

### Step 6: Verify Tokens and Applications

Issue fresh tokens and test actions at the API. Account for old tokens, application sessions, and caches; do not treat group changes as instant revocation.

If using both OIDC and SAML, test each integration contract. One application may read roles while another reads group paths or attributes, experiencing different impacts.

### Step 7: Retire the Old Model

Remove old mappings or groups only after confirming no needed dependencies remain. Groups still serving organizational purposes can be kept with their permission-granting duties removed if that is the target design.

Deleting parent groups can affect the entire subtree underneath. Know the actual scope of a delete operation before executing it, rather than using delete-and-recreate to rename or clean up configurations.

## 14. Applied Scenario

An enterprise uses its organizational tree to manage all Billing permissions:

```text
/company/finance
  role: invoice.read
  role: invoice.approve
  ├── permanent
  ├── contractors
  └── temporary-read-only
```

After a staffing expansion, contractors and read-only staff all inherit approval permissions from the parent. The support team adds a `no-approve` group, yet the application has no deny logic so the permission is not cancelled. Several people were also directly assigned the approval role to patch earlier issues.

Analysis must clarify three root issues:

1. Sensitive permissions were placed on an overly broad node.
2. Group names were used as a non-existent negation policy.
3. Direct exceptions fractured permission sources.

The target model can keep `/company/finance` for organization and move permissions to `/access/billing/...` groups with clear owners and access-request workflows. The API uses `invoice.approve`, verifies tenant, and blocks self-approval. Direct roles are inventoried to retain or revoke intentionally.

During migration, removing parent roles before new groups are ready can cause outages. Conversely, adding new groups while leaving old permissions indefinitely fails to fix the risk. The plan must compare per-principal permissions, handle tokens/sessions, and clearly close the transition phase.

The outcome to prove is that read-only contractors cannot approve, valid approvers continue working, nobody accesses the wrong tenant, and operations teams can explain the source of every sensitive permission.

## 15. Criteria of a Manageable Model

A good group model does not need to be tiny or completely flat. It must satisfy these criteria:

- Every group has a clear purpose and owner.
- Permissions inherited at parent nodes fit the entire subtree.
- Multiple memberships do not accidentally break separation of duties.
- Security-relevant attributes have governed sources and conflict-resolution rules.
- Applications have stable permission contracts rather than accidentally depending on every organizational change.
- Tenant boundaries and resource conditions are enforced at appropriate points.
- Permission sources can be traced, revoked, and verified after changes.
- Structural refactoring relies on comparing actual permissions and behavior.

Groups should help humans understand and manage permissions. When a group tree turns into a secret language remembered by only a few people, bring permission semantics, data scope, and business conditions back into clear, verifiable contracts.