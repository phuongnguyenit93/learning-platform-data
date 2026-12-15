# Realm Role, Client Role, and Group

A system may have thousands of users but only a few dozen types of business permissions. If every permission is assigned directly to each individual, department transfers, offboarding, or policy changes become hard to control. Keycloak provides roles and groups to organize this problem, but they answer different questions.

**A role represents a role or permission meaningful to the system; a group organizes a set of users and the permission mappings applied to them.** Realm roles and client roles differ in their definition namespace. Applications and APIs need to know precisely which scope a role belongs to before using it to make access decisions.

## 1. Comparing the three concepts

| Concept | Scope | Example | Typical purpose |
| --- | --- | --- | --- |
| Realm role | Defined at the realm level | `employee`, `partner` | Roles with general meaning across the identity domain |
| Client role | Defined within a client of the realm | `invoice-api:read`, `invoice-api:approve` | Roles belonging to the permission contract of a specific application or service |
| Group | A set of users in the realm, optionally organized hierarchically | `/employees/finance` | Organizing users by structure and assigning roles by group |

The notation `invoice-api:approve` in this article shows both the client and the role name. This is an explanatory convention, not a requirement that role names stored in Keycloak contain `:`.

A realm role is not by default a server-wide administrative permission. The name `admin` also holds no special inherent power for applications; meaning depends on which role it is, where it is defined, and which component enforces the corresponding policy.

Nor do client roles exist solely for web frontends. A client can represent an API; a login-facing client for users can receive access tokens containing the API's appropriate roles depending on token issuance configuration.

## 2. Namespace is part of a permission's meaning

Suppose there are two clients:

```text
Client invoice-api:
    read
    approve

Client inventory-api:
    read
    adjust-stock
```

Two roles sharing the name `read` are still two different permissions. The invoice API must check the `read` role within the `invoice-api` scope; do not search for any `read` string in the token and treat it as sufficient authorization.

Likewise, a realm role named `read` and a client role named `read` are not the same object. An integration contract should specify everything explicitly:

```text
Trusted issuer: realm workforce
Target API receiving token: invoice-api
Permission claim: resource_access.invoice-api.roles
Required role to approve: approve
Additional conditions: matching unit and within approval limit
```

This contract must also include token and audience verification. Having a claim with the right name does not prove the token is valid or issued for the current API.

## 3. Groups help manage sets of users

Instead of assigning invoice-reading permissions to each accounting employee individually, you can create a group and assign the roles to the group:

```mermaid
flowchart LR
    L[Lan] --> G[Group employees/finance]
    M[Minh] --> G
    G --> E[Realm role employee]
    G --> R[Client invoice-api: read]
```

Users who become members of the group receive the group's role mappings. A person can belong to multiple groups; effective permissions must be evaluated across all relevant sources.

Groups can have child groups. For example:

```text
/employees
    /finance
        /approvers
    /sales
```

With hierarchical realm groups, child groups and users belonging to child groups can inherit role mappings from parent groups. Keycloak describes this inheritance relationship in the [Groups section of the Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html#groups).

Therefore, assigning a powerful role at a parent group affects more people than assigning it only at a leaf group. Moving a group to another branch can also alter effective permissions; this is an authorization change, not merely a cosmetic org-tree adjustment.

## 4. Direct assignment and indirect assignment

A user can receive the same role through multiple paths:

| Source | Example |
| --- | --- |
| Direct assignment | Lan is assigned `invoice-api:read` |
| Current group membership | Lan belongs to `/employees/finance`, which has `invoice-api:read` |
| Parent group inheritance | Group `/employees` has realm role `employee` |
| Composite role | Role `invoice-approver` includes `invoice-api:read` and `invoice-api:approve` |
| Provisioning or identity linking workflow | A process assigns roles/groups based on a managed identity source |

If you remove a directly assigned role while a group still grants that role, the user retains the effective permission. If a user leaves one group but remains in another group granting the same role, the permission may also remain.

When checking "has the permission been revoked?", you must trace every grant path. Looking only at direct assignments is not enough.

## 5. Composite roles bundle related roles

A composite role is a role that contains other roles. It helps represent a reusable capability bundle, for example:

```text
Realm role invoice-approver (composite)
    ├── Client role invoice-api:read
    └── Client role invoice-api:approve
```

When assigning this composite role to a user or group, the included roles become part of the effective permission set according to configuration. A composite can combine realm-level roles and client roles within the appropriate management domain.

Both groups and composites can grant permissions indirectly, but their purposes differ:

| Need | Appropriate tool to consider |
| --- | --- |
| Managing people who belong to the accounting department | Group |
| Defining the "invoice approver" capability bundle | Composite role |
| Representing a specific permission on the invoice API | Client role |
| Representing a role shared across the entire identity domain | Realm role |

Do not nest composites so deeply that no one can explain where a permission comes from. Changing a child role inside a composite can change permissions for everyone receiving that composite, including via groups.

## 6. Effective permission model: union of multiple grant paths

A simple mental model:

```text
Roles assigned directly to the user
    + roles from associated groups and inheritance
    + roles expanded from composites
    = effective role set
```

The `+` sign represents a set union of permissions, not arithmetic addition. Do not assume that a "restricted" group will automatically negate a role granted by another group. If deny policies, limits, or contextual conditions are needed, they must be designed and enforced in an appropriate authorization mechanism.

For example, Lan belongs to both `finance-readers` and `finance-approvers`. If the first group grants `read` and the second grants `approve`, Lan can receive both. Renaming the first group to `read-only` does not make the `approve` role disappear.

This is why **user membership**, **role bundle definitions**, and **API authorization policies** should be separated into independently auditable parts.

## 7. Effective roles vs. roles appearing in a token

Having a role in Keycloak does not guarantee every token issued to the user contains that role. The outcome also depends on role scope mappings, client scopes, protocol mappers, and token-issuance flow configuration.

You can picture two steps:

```text
User's effective role set
        ↓ filtered by token issuance scope
Roles permitted to be included for the current client
        ↓ protocol mappers and token type
Actual claims in the token or assertion
```

Role scope mappings constrain which roles are included in tokens; mappers control how that information is represented. Refer to [Role Scope Mappings](https://www.keycloak.org/docs/latest/server_admin/index.html#role-scope-mappings).

Example of an access token with unrelated fields omitted:

```json
{
  "iss": "https://login.example.test/realms/workforce",
  "aud": ["invoice-api"],
  "realm_access": {
    "roles": ["employee", "invoice-approver"]
  },
  "resource_access": {
    "invoice-api": {
      "roles": ["read", "approve"]
    }
  }
}
```

This payload illustrates a common representation when the corresponding mappers are applied. It is not a usable token and does not guarantee every Keycloak configuration will generate these exact claims. Group claims also do not appear automatically just because a user joined a group; a contract and corresponding mapping are required if the application uses group claims.

Do not assume OAuth `scope` and roles are always the same concept. `scope` is part of the protocol contract; a role is part of the configured authorization model. They can be connected via configuration, but they are not arbitrarily interchangeable.

## 8. From roles to resource access decisions

An API should not merely check `approve` and approve any invoice:

```text
canApprove(caller, invoice):
    require valid token for invoice-api
    require caller has client role invoice-api:approve
    require caller is permitted to operate on the unit owning the invoice
    require invoice is pending approval
    require amount does not exceed caller's approval limit
```

This pseudocode expresses policy; it does not replace a token verification library. In a concrete deployment, limits and unit scopes may come from business data or a managed policy source.

Roles are suited for relatively stable capabilities such as reading, approving, or administering a resource type. Creating a new role for every single invoice can cause role explosion and make lifecycle management unmanageable. When permissions depend on millions of individual resources, a model better suited to ownership relationships, attributes, or per-resource policies is needed.

Groups also do not automatically enforce tenant isolation. A user belonging to a group for tenant A must be blocked at the server when accessing tenant B's resources, even if they already hold the right action role.

## 9. End-to-end scenario: granting and revoking accounting permissions

Suppose the configuration is:

```text
/employees
    role: employee

/employees/finance
    role: invoice-api:read

/employees/finance/approvers
    role: invoice-approver (composite)
        ├── invoice-api:read
        └── invoice-api:approve
```

Lan belongs only to the `approvers` group at the bottom of the tree. The permission set to evaluate includes roles granted at that group, roles inherited up the tree, and roles expanded from the composite.

| Change | Outcome to verify |
| --- | --- |
| Lan leaves `approvers` and joins `finance` | Loses the grant path for `approve`, still receives `read` if no other grant exists |
| Remove `approve` directly assigned to Lan | Insufficient to revoke if a composite or group still grants it |
| Remove `approve` from the composite | Affects everyone receiving that composite via any path |
| Assign `approve` to `/employees` | May unexpectedly broaden permissions to many branches |
| Remove role from current configuration | Already-issued tokens must be handled according to lifecycle and actual verification mechanisms |

When a user changes departments, the process must reconcile memberships, leftover direct assignments, and automated sources. If an external provisioning source keeps reapplying old permissions, a manual edit in Keycloak may not last.

## 10. Default roles and default groups need least privilege

Default configurations can make onboarding consistent, while simultaneously broadening the set of recipients for permissions. Before placing a role into defaults, answer:

- Which user types does the current creation/import process apply this configuration to?
- Does the role grant access to sensitive data or administration?
- Does a default group inherit roles from parent groups?
- Can a default-assigned composite change its contents later?
- Can the system detect newly broadened permissions for existing or new users?

Do not use powerful business roles such as `invoice-api:approve` as defaults just to avoid an insufficient-permission screen in a lab. Onboarding configurations must be tested with new accounts and the environment's actual identity creation paths.

## 11. Hands-on lab procedure

1. Create a lab realm and a client representing an API, such as `invoice-api`.
2. Create client roles `read` and `approve`; create realm role `employee`.
3. Create group `finance`, and assign `employee` and `invoice-api:read` to the group.
4. Create composite role `invoice-approver` containing `invoice-api:read` and `invoice-api:approve`.
5. Create child group `approvers`, assign the composite, and place a dummy user into the child group.
6. Observe effective permissions and explain each grant path.
7. Configure appropriate token scopes/mappers for the login client and inspect the resulting claims.
8. With the lab API, test an account missing the role, a wrong tenant, and a token with the wrong audience.
9. Revoke the permission one source at a time; obtain a new token result and separately examine the impact of old tokens under the designed policy.

You do not need many accounts to see the issue: one user receiving a permission from two sources is enough to illustrate why revocation must trace grant paths.

## 12. Verifiable design principles

- Explicitly specify the realm and client containing each important role.
- Use groups to organize sets of users; use roles to describe meaningful capabilities in the permission contract.
- Keep composites simple enough to explain the impact of any change.
- Evaluate effective permissions across all sources, including inheritance and automation.
- Constrain permission information in tokens to the needs of the client and API.
- Enforce permissions on the server side while checking the resource and tenant.
- When revoking permissions, check both the current configuration and the lifecycle of already-issued evidence.

A solid model answers three questions for every permission: **who receives the permission, through which path, and which component uses that permission to authorize a specific action**. If you cannot trace the grant path, the model is not clear enough to administer safely as users and applications grow.
