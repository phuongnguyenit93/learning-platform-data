# Groups, Subgroups, and Group Attributes

When a system has many users and applications, assigning individual roles to every person quickly becomes unmanageable. Groups in Keycloak help manage sets of users sharing a common characteristic or responsibility, while centralizing role mappings and related attributes.

A group can contain subgroups, forming an organizational tree. That structure reduces configuration duplication, but also creates permission inheritance paths: changes to a parent group can affect many users in branches underneath. Therefore, designing the group tree is part of authorization design, not merely organizing a directory.

This lesson presents how to model groups, distinguish direct membership from inherited permissions, use group attributes, and deliver needed information to applications. The principles apply to OIDC/SAML systems, APIs, and multi-tenant environments, independent of programming language.

## 1. What Problem Do Groups Solve?

Suppose the Billing application has the roles:

```text
billing-api:invoice.read
billing-api:invoice.create
billing-api:invoice.approve
```

If there are 200 invoice readers, assigning `invoice.read` directly to each person creates 200 authorization decisions to track. A group such as `/finance/readers` can receive this role, after which users join or leave the group according to job responsibilities.

Benefits include:

- Centralizing shared permissions in one place.
- Representing permission sources by job function or organization.
- Supporting onboarding, department transfers, and offboarding workflows.
- Reducing configuration drift from manual per-person grants.
- Centralizing shared metadata such as unit code or cost center code.

Groups do not automatically create a complete data policy. A user belonging to a tenant A group does not mean every API automatically filters tenant A data. Applications still need to verify resource scope and business conditions.

### Groups, Roles, and Attributes Are Three Different Concepts

| Concept | Primary question | Example |
|---|---|---|
| Group | Which collection does the user belong to? | `/finance/approvers` |
| Role | Which capabilities is the user allowed to perform? | `invoice.approve` |
| Group attribute | What metadata does this collection have? | `cost_center = FIN-01` |
| Application policy | When is a specific action allowed? | Only approve invoices in the same tenant and created by someone else |

A group can have multiple roles and multiple attributes. A user can belong to multiple groups. You do not need to create a role just to replace every classification attribute, nor should you force applications to infer all permissions from group names.

## 2. Group Tree Structure in Keycloak

A group has its own identifier, name, and parent-child relationships. A group can have multiple subgroups; a group has one parent in the tree at a time. Top-level groups have no parent group.

Example:

```text
/tenants
├── tenant-a
│   └── finance
│       ├── creators
│       └── approvers
└── tenant-b
    └── finance
        ├── creators
        └── approvers
```

Two groups with the same name `approvers` can still be two distinct objects because they sit under different parents. Distinguish:

- **Group ID:** object identifier used for administrative operations and links.
- **Name:** name of a single node, such as `approvers`.
- **Path:** path by tree position, such as `/tenants/tenant-a/finance/approvers`.

Group ID is suitable for identifying administrative objects. Path is useful for human readability and configuring mappers, but can change if a group is renamed or moved to another parent. Do not treat path as an immutable identifier.

Avoid confusing separator characters in group names and standardize naming conventions. If special characters are present, verify how the deployed version represents, escapes, and emits paths. Do not naively split strings on `/` while ignoring actual formatting rules.

### Direct Membership Is Not the Same as Effective Permissions

Lan is added directly to:

```text
/tenants/tenant-a/finance/approvers
```

Lan can receive roles from that group and parent groups along the path. This should not be described as Lan having been added directly to every ancestor node.

The distinction matters when reading membership reports, calling APIs, or investigating permission sources. A screen or response listing memberships may represent direct members, whereas permission evaluation also considers ancestors. You must know which relationship type the data you are viewing reflects.

## 3. How Are Permissions Inherited Down the Tree?

Suppose the configuration is:

```text
/tenants/tenant-a
  role mappings: no business roles

/tenants/tenant-a/finance
  role mappings:
    billing-api:invoice.read

/tenants/tenant-a/finance/approvers
  role mappings:
    billing-api:invoice.approve
```

Lan, as a direct member of `approvers`, receives the ability to read invoices from `finance` and the ability to approve from `approvers`, in addition to permissions Lan has from other sources.

```mermaid
flowchart TD
    T[tenant-a: tenant metadata] --> F[finance: invoice.read]
    F --> A[approvers: invoice.approve]
    A --> U[Lan is a direct member]
    F -. inherited permission .-> U
    A -. group permission .-> U
```

A useful mental model is the union of permissions:

```text
user's effective roles
  = directly assigned roles
    + roles from joined groups
    + roles from ancestors of those groups
    + roles expanded via composites
```

The `+` here denotes set union, not additive privilege counts. The same role appearing through two sources does not create two different permission levels.

### Groups Do Not Provide a Default Role Negation Mechanism

Suppose a parent group has `invoice.approve`, while a subgroup named `read-only` does not have this role. Users in the subgroup can still inherit approval permission from the parent. The name `read-only` and omitting the role assignment do not constitute a deny rule.

A `no-export` group likewise does not automatically cancel `invoice.export` received from elsewhere. If deny conditions are needed, an enforcement policy must be designed at the appropriate layer with clear precedence rules.

Therefore, place on parent groups only permissions genuinely appropriate for every member of the entire subtree. Special permissions should reside on narrower branches or groups.

### Users Belonging to Multiple Branches

Lan can simultaneously belong to `/finance/approvers` and `/support/readers`. Effective permissions can be the union of both branches. The group tree does not force a user to pick a single organizational position.

When revoking permissions, all grant sources must be found. Removing Lan from one group does not guarantee Lan loses a role if the same role comes from another group, a composite, or direct assignment.

## 4. Designing the Group Tree Along One Clear Dimension of Meaning

A tree with too many levels can make permissions hard for administrators to predict. A tree mixing organization, tenants, environments, and individual exceptions also easily creates erroneous inheritance paths.

Hard-to-govern example:

```text
/company/production/vietnam/finance/managers/special-users/temp-approve
```

The path name does not explain which level carries permissions, which level is mere metadata, and how temporary permissions expire.

Determine up front:

- Does the group tree represent organization, tenants, or job responsibilities?
- Which nodes are strictly for classification and hold no role assignments?
- Which nodes are permitted to have role mappings?
- Who must approve changes to parent nodes?
- Can users belong to multiple tenants or multiple functional branches?
- By what mechanism are temporary permissions revoked?

You can use semantically separated branches such as:

```text
/org/finance
/org/operations

/access/billing/readers
/access/billing/approvers
```

This lets you distinguish organizational units from authorization groups, though it can create additional memberships to manage. There is no single standard tree for every system; the choice must balance understandability, security boundaries, and automation capability.

Do not create per-individual groups in bulk just to simulate direct role assignment. Individual exceptions need a dedicated tracking process with expiration and accountability.

## 5. Group Attributes Are Structured Metadata

Groups can carry key-value attributes. In administrative representations, an attribute typically holds a list of string values, even when business logic uses only one value.

Attribute representation example:

```json
{
  "name": "finance",
  "attributes": {
    "cost_center": ["FIN-A"],
    "department_code": ["FIN"],
    "support_region": ["apac", "emea"]
  }
}
```

This example illustrates group metadata; it does not automatically generate corresponding token claims and is not a schema automatically enforced by Keycloak for every application.

### Choosing Attributes by Purpose

| Attribute | Potentially suitable purpose | What needs to be defined |
|---|---|---|
| `department_code` | Unit classification | Data source and unit-change process |
| `cost_center` | Cost allocation | Single value or multiple values? |
| `tenant_id` | Tenant reference | Is it used in authorization and who may edit it? |
| `support_region` | Support region assignment | How multiple regions are represented |
| `data_classification` | Policy metadata | Allowed value set and enforcement mechanism |

Do not treat free-form metadata as trusted data merely because it is stored in the IAM system. Trustworthiness also depends on who has edit permission, where the data originates, and whether validation exists.

For example, if `tenant_id` determines data scope, permission to edit that attribute becomes a sensitive security permission. If an administrator who is only supposed to edit descriptive names can inadvertently edit `tenant_id`, they can alter access scope.

### Building an Attribute Contract

Each attribute used by applications should have at minimum:

```text
key: tenant_id
semantics: tenant identifier recognized by the business system
business type: single value or list, explicitly specified
authoritative source: tenant system or approved governance process
authorized editors: designated admin group
validation: value exists, non-empty, valid format
behavior on missing/conflict: deny or handle per explicit policy
```

Do not use `"true"`/`"false"` strings, JSON nested inside strings, or comma-separated lists without agreeing on how they are parsed. A multi-valued attribute may need an actual list rather than a string `"a,b,c"` that each application interprets differently.

## 6. Attribute Inheritance Must Be Distinguished from Profile Copying

Keycloak supports a group model with attributes and hierarchy. However, three layers must be separated:

1. **Storage location:** whether the attribute sits directly on the user, current group, or parent group.
2. **Retrieval mechanism:** whether the reading component looks up or aggregates attributes from groups and ancestors.
3. **Emission mechanism:** which values the mapper puts into tokens/assertions and in single-valued or multi-valued form.

A user belonging to a group with `cost_center` does not mean Keycloak has copied that value into a user attribute on the profile. The profile manager, user REST API, and protocol mappers may represent or resolve attributes in different ways.

When using mappers or lookup mechanisms that support group attributes, verify inheritance, precedence, and aggregation rules in the actual configuration. Do not deduce final output merely from seeing an attribute on the group tree.

### Conflicts Are a Contract Issue, Not Picking Any Arbitrary Value

Suppose:

```text
Parent group /tenants/tenant-a:
  tenant_id = tenant-a

Child group /tenants/tenant-a/finance:
  cost_center = FIN-A

Another group Lan also joins:
  tenant_id = tenant-b

User Lan:
  may also have an attribute with the same key at user level
```

If the application needs a single `tenant_id`, having multiple sources is a situation that must be handled. Do not take the "first element" and assume it is the current tenant. List order or lookup order should not become an accidental security policy.

There are three common design approaches:

- Mandate the attribute be single-valued and reject conflicting data in the governance process.
- Emit a list of allowed tenants, then have the application verify the selected tenant is in the list.
- Manage tenant scope in a separate authorization source, using groups as an administrative input rather than the final decision source.

Whichever approach you choose, test cases where the user has a value with the same key, multiple groups have the same key, and parent/child groups have different values. If the mapper has an aggregation option, multi-value and precedence settings must be verified with real tokens.

## 7. Creating Groups, Subgroups, and Adding Members

### Operations in the Admin Console

Button names may vary by version, but the workflow should ensure:

1. Select the right realm.
2. Open the Groups area.
3. Create top-level groups with approved names.
4. Select the right parent group and create subgroups.
5. Assign role mappings to the right client or realm per design.
6. Add attributes with clear keys, cardinality, and authoritative sources.
7. Add test users to the right target groups.
8. Verify memberships and effective permissions before expanding membership count.

Separating structure creation from broad permission granting helps catch errors before impacting many users. A newly created group with the right name does not mean its role mappings and attributes are already right.

### Admin REST API Examples

The following examples illustrate administrative resources; they do not include real tokens or authorization policies for automation accounts.

Create a top-level group:

```http
POST /admin/realms/{realm}/groups
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{
  "name": "tenants"
}
```

Create a subgroup under a specified parent:

```http
POST /admin/realms/{realm}/groups/{parent-group-id}/children
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{
  "name": "tenant-a",
  "attributes": {
    "tenant_id": ["tenant-a"]
  }
}
```

Add a user to a group by ID:

```http
PUT /admin/realms/{realm}/users/{user-id}/groups/{group-id}
Authorization: Bearer <admin-access-token>
```

Leave a group:

```http
DELETE /admin/realms/{realm}/users/{user-id}/groups/{group-id}
Authorization: Bearer <admin-access-token>
```

Do not substitute a group name or path for a group ID if the endpoint requires an ID. When searching groups via API, handle pagination and search scope according to the endpoint contract; do not treat the first page of results as the entire tree.

When updating attributes, read the current state and construct the payload according to the update method supported by the version. Do not send a partial representation and assume all other attributes or links are preserved. Automation tools should log expected changes clearly and verify results after writing.

## 8. Delivering Groups and Attributes to Applications

### Membership Does Not Automatically Become a Claim

A user being a member of a group does not guarantee the access token contains the group list. With OIDC, appropriate mappers and client scopes must be configured; with SAML, corresponding attribute mappers are needed.

A Group Membership mapper can emit short group names or full paths depending on configuration. If two branches both have a group named `approvers`, emitting short names can lose distinguishing information.

Illustrative claim example:

```json
{
  "sub": "user-lan",
  "groups": [
    "/tenants/tenant-a/finance/approvers"
  ]
}
```

Do not infer that the claim always lists every ancestor merely because roles inherit through ancestors. How the mapper represents membership must be verified. Similarly, do not assume the paths appearing in the claim are the full set of sources of the user's effective roles.

### Group Attributes Need Mappers and Clear Resolution Rules

If you want to include `cost_center` or a tenant list in a token, decide the attribute source, how values are retrieved from groups, how they are aggregated, and the claim format. Default mappers or environment-configured mappers may have differing capabilities; some requirements may need custom integration.

Applications must verify the token before trusting claims. Do not let a browser send self-declared group or tenant JSON and use it as authorization evidence.

In multi-protocol systems, the same business meaning may be represented differently:

| Item | OIDC | SAML |
|---|---|---|
| Membership | Claim via mapper | Attribute in assertion |
| Single/multi-valued attribute | String or array per contract | Number of AttributeValues per configuration |
| Trust source | Verified token with right issuer/audience | Verified assertion with right acceptance conditions |

Do not apply OIDC JSON paths to SAML or assume every client receives the same data.

### Emit Only Necessary Data

Group trees can reveal organizational structure, tenants, sensitive roles, or internal projects. Tokens containing all groups can also grow significantly in size.

Include only the claims needed by the receiving client. If an API only needs `invoice.read`, it may not need to know the full organizational tree. If an API needs tenant data, designing an explicit tenant contract is usually easier to govern than forcing the API to parse arbitrary group paths.

Group claims do not automatically replace role claims. Using groups for authorization decisions must be agreed upon as an integration contract; do not let each API interpret group names in its own ad-hoc way.

## 9. Tenant Boundaries and Common Mistakes

### A Tenant Tree Does Not Automatically Create Data Isolation

Placing tenant A and tenant B under two different groups does not turn the realm into two independent administrative zones. Consider simultaneously:

- Who may view and edit each tenant's groups.
- Who may add members to a tenant branch.
- Who may edit attributes that determine data scope.
- Effective roles from other branches.
- Data filtering policies at the API.
- Direct administrative paths that might bypass a support portal.

If stronger administrative isolation is required, evaluate a separate-realm model or appropriate tenant architecture rather than relying solely on tree position.

### Path Matching Must Respect Boundaries

Prefix string checks for `/tenants/tenant-a` can accidentally match `/tenants/tenant-ab`. If using paths for authorization decisions, match structurally and with exact rules, while controlling renames and parent moves.

Prefer explicitly defined tenant identifiers and authorization sources when design permits. Whether using paths or attributes, data must come from a verified trusted source.

### Default Groups Must Contain Safe Baseline Permissions

Keycloak has a default groups mechanism in appropriate configurations to put new users into default groups under supported flows. Do not place administrative permissions, financial permissions, or sensitive tenant access on default groups for users who can self-register.

Check the specific user creation paths in use: self-registration, administration, import, identity brokering, or external sync. Do not assume changing default groups retroactively updates all existing users in the same way.

## 10. Group Lifecycle and External Data Sources

### When Users Transfer Departments

A transfer process from an old group to a new group must define clear ordering and transition windows. Simply adding the new group while forgetting to leave the old group can cause old and new permissions to accumulate.

Example:

```text
Before transfer: /finance/creators
After transfer:  /finance/approvers
```

If a user unexpectedly retains both memberships, they could both create and hold approval rights. The backend still must enforce the no-self-approval rule; membership governance must reduce the chance of misprovisioning in the first place.

### When Changing Roles or Attributes on a Parent Group

Before changing, identify:

1. Subgroups and members that may be affected.
2. Roles assigned at the parent and roles expanded through composites.
3. Attributes consumed by mappers or applications.
4. Existing tokens, sessions, and caches.
5. A rollback plan if results are incorrect.

Adding a role to a high-level node can grant permissions to an entire branch. Removing a tenant attribute can make claims disappear or change conflict resolution. Both changes must be treated as security changes.

### When Renaming, Moving Parents, or Deleting Groups

Renaming or moving parents can change paths. Moving parents can also change inherited roles and attributes. Systems checking paths, mappers, or sync tools must be evaluated beforehand.

Deleting a group can affect the entire subtree underneath and related memberships depending on the operation performed. Do not delete a parent node just to "clean up names" without inventorying consequences. Deleting a group normally does not delete user accounts, though roles provided by the group may cease to be a permission source for users.

### When Groups Come from LDAP or Federated Sources

If groups or memberships are synchronized from LDAP or an external source, determine which source is authoritative. An edit in Keycloak may be overwritten on the next sync or disallowed, depending on configuration mode.

Check sync intervals, revocation latency, handling of groups deleted at the source, and tree mappings. Do not rely on a temporary manual edit to fix an erroneous permission if the next sync will recreate that permission.

External sources must also protect group administration permissions. Someone editing memberships in the source system can indirectly grant application permissions in Keycloak.

## 11. Permission Revocation and Governance Evidence

Removing membership changes the permission source for subsequent evaluations/issuances. It does not automatically modify every already-issued access token or every separate session an application holds.

With JWTs verified locally by an API, old roles or claims may remain accepted until the token expires unless an appropriate supplementary revocation mechanism exists. Applications may also cache permissions or store tenant information in their own sessions.

Policies must state clearly:

- Desired permission revocation timeframe.
- Latency from external sync sources.
- Token lifetime and refresh handling.
- Handling of sessions, tokens, and caches during emergency revocation.
- How to check whether a user still receives the same permission from another source.

Audits should record the admin actor, realm, group ID, user ID where applicable, change type, timestamp, outcome, and request/approval reference. For sensitive role/attribute changes, retain before-and-after information at the needed level of detail.

Do not log access tokens, cookies, or full profiles merely to investigate memberships. Protect evidence stores from unauthorized deletion or tampering, especially when group administrators can grant broad permissions.

## 12. Complete Scenario: Tenant A Approvers Group

Business requirements:

- Approvers may read and approve invoices belonging to tenant A.
- May not approve invoices they created themselves.
- Do not have bulk data export permission.
- The finance group has cost center code `FIN-A`.

Illustrative configuration:

```text
/tenants/tenant-a
  attributes:
    tenant_id = tenant-a

/tenants/tenant-a/finance
  attributes:
    cost_center = FIN-A
  role mappings:
    billing-api:invoice.read

/tenants/tenant-a/finance/approvers
  role mappings:
    billing-api:invoice.approve
```

Lan is added to the `approvers` group. Expected design outcomes:

1. Lan receives exactly the two business roles from this branch and does not receive `invoice.export`.
2. Tenant data source is clearly configured; if emitting a tenant claim, actual tokens have the right value without conflicts.
3. The Billing API verifies the token, right audience, roles of the right client, and tenant scope.
4. The API denies Lan when approving an invoice she created herself.
5. When Lan leaves the group, the system has a revocation mechanism matching the defined timeframe.
6. Audits identify who added Lan, to which group, and under which request.

Do not conclude a design is correct merely because the Groups screen displays Lan in the desired position. Observe effective permissions and application behavior.

## 13. Verification Test Cases

| Case | What to confirm |
|---|---|
| User only in subgroup | Receives right roles from subgroup and ancestors |
| Parent group granted new role | Affected user scope matches expectations |
| Subgroup named `read-only` under parent with write permission | Group name is not mistaken for a deny policy |
| User belongs to multiple branches | Combined permissions and attributes do not create unintended access |
| Duplicate attributes on user, parent, and child | Resolution rules follow the defined contract |
| Two groups with same name under two parents | Claims and admin tools distinguish them accurately |
| User belongs to multiple tenants | Selected tenant is verified, not arbitrarily picking the first value |
| Revoking a membership | Check remaining permission sources and old tokens |
| Renaming or moving parent | Evaluate paths, inherited permissions, and integrated systems |
| Syncing groups from external source | Changes are not unexpectedly overwritten; latency is known |
| Client does not need org info | Does not receive the entire unnecessary group tree |
| New user enters default group | Receives only safe baseline permissions per policy |

A group model operates well when administrators can explain both its structure and consequences: what each node is for, where roles come from, how attributes are resolved, and what data applications rely on to authorize actions. The clearer the group tree's meaning, the more controllable granting, revoking, and tracing permissions become.