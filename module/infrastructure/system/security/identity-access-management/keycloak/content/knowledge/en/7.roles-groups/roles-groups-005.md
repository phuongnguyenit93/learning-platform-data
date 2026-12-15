# Assigning Roles Directly or Through Groups

In Keycloak, a user can receive a role by being assigned directly or by becoming a member of a group that holds the corresponding role. Both approaches produce effective permissions, but they differ in how they are managed, how easily the grant source can be explained, and how convenient it is to revoke permissions.

This lesson belongs to the **Roles and groups** chapter, focusing on choosing an assignment method, operating within the right realm/client scope, checking permissions after assignment, and avoiding unintended permission retention. The principles apply to web applications, APIs, mobile applications, and systems using OIDC or SAML, independent of the application's language or framework.

## 1. Roles, Groups, and Role Mappings Have Distinct Responsibilities

A **Role** represents a role or capability that the system uses when deciding access permissions. For example: reading courses, editing content, or approving publication.

A **Group** collects users for an administrative purpose: organization, department, job function, or permission group. A group can carry role mappings and have a parent-child structure.

A **Role mapping** is the relationship assigning a role to an object, such as a user or a group. Assigning a mapping does not create a new role and does not change the functional definition of the role inside the application.

Example:

```text
Role: course-api:course.read
Role: course-api:course.edit
Group: /workforce/course-authors
User: An
```

There are two ways to grant the ability to read courses to An:

```text
Method 1: An → role course.read

Method 2: An → group course-authors → role course.read
```

In both cases, An can have the effective role `course.read`. However, the application only allows reading when it actually checks the role and related conditions. Keycloak does not automatically implement access control inside every API merely because a role was created.

## 2. Both Realm Roles and Client Roles Can Be Assigned

| Role type | Identifier scope | Example | Use case |
|---|---|---|---|
| Realm role | Within the realm | `employee` | Concept shared across the realm scope |
| Client role | Within a client | `course-api:course.read` | Permission tied to a specific application or resource |

Both users and groups can receive realm roles or client roles according to granted administrative permissions.

Two clients can both have a role named `admin` yet carry different meanings. When inspecting or recording changes, you must keep the full scope:

```text
Correct: realm learning, client course-api, role course.edit
Missing context: added editor role for An
```

In particular, application client roles and Keycloak administrative roles are different permissions. Do not grant realm administration permissions merely so an application receives a similarly named role string.

## 3. Assigning Roles Directly to Users

### 3.1. Mechanism

The role is assigned directly to the account:

```text
An
├── course-api:course.read
└── course-api:course.publish
```

This approach is easy to understand when the number of users and roles is small. In the Admin Console, the administrator opens the right realm, selects the user, navigates to the role mapping area, and assigns an existing role. Button labels or UI locations may vary across versions.

Before assigning, verify the realm/client filter and match the exact role. Identical role names are not enough to conclude two roles represent the same permission.

### 3.2. When Is It Appropriate?

Direct assignment can be suitable for:

- An approved exception for a specific individual.
- Temporary permissions managed by an explicit revocation workflow.
- Small-scoped remediation or migration steps.
- Lab environments needing to illustrate simple relationships.

However, standard role mappings should not be assumed to have automatic expiration. If policy says a permission only lasts until the end of the day, an orchestrator, scheduled job, or governance workflow must actually revoke the mapping at that time. Writing an expiration date in a note does not automatically invalidate the permission.

### 3.3. Limitations When Used Broadly

If each person is assigned dozens of individual roles, the organization struggles to answer:

- Which set of roles does a new hire in the same function need?
- Who still retains permissions after transferring departments?
- Which permissions are exceptions and which are standard?
- Under which request was a role assigned and when does it need review?

The simplicity of a single assignment can turn into high overhead when managing thousands of accounts. When many people regularly need the same set of permissions, groups usually provide a clearer management structure.

## 4. Assigning Roles Through Groups

### 4.1. Mechanism

Administrators assign roles to a group and place users into the group:

```text
/workforce/course-authors
├── role course-api:course.read
└── role course-api:course.edit

An   → member of course-authors
Bình → member of course-authors
```

An and Bình receive effective roles through membership. Changing a group's role mappings affects people receiving permissions via that group, so impact scope must be assessed before editing.

The group itself does not need to appear in the token for the group's roles to become effective roles. Emitting a group claim is a separate configuration from a user inheriting roles from a group.

### 4.2. Inheritance from Parent Groups

Users belonging to a subgroup can receive roles from parent groups in the hierarchy tree.

```text
/workforce
│   role: employee
│
└── /course-authors
        role: course-api:course.read
        role: course-api:course.edit
```

An, as a member of `/workforce/course-authors`, can receive both the `employee` role from the parent group and the subgroup's roles.

That does not mean members of the parent group automatically become members of every subgroup. Inheritance direction must be understood properly: parent-child relationships can expand permissions for people in child branches, not give everyone at the parent every permission of lower branches.

Placing a sensitive role on a parent group can expand permissions for many unrelated branches. An administrative organizational tree is not necessarily an appropriate permission tree.

### 4.3. A User Can Belong to Multiple Groups

Example:

```text
An
├── /departments/content
├── /permissions/course-authors
└── /permissions/report-readers
```

Permissions coming from groups are combined additively. Adding An to a group with fewer permissions does not remove permissions already held from another group.

Group purpose should be distinguished in governance conventions. Organizational groups can serve HR synchronization; permission groups can represent approved job functions. It is not strictly mandatory to split into two trees, but every group holding roles must have a clear purpose and owner.

## 5. Effective Permissions Are the Aggregation of All Grant Paths

### 5.1. Must Inspect Direct, Group, and Composite Roles Together

Suppose:

- An is directly assigned `course.publish`.
- An belongs to a group carrying `course.author`.
- `course.author` is a composite containing `course.read` and `course.edit`.
- The parent group carries the realm role `employee`.

When evaluating permissions, you must include roles received through all of those relationships.

A conceptual model can be used:

```text
D = set of roles directly assigned to the user
G = set of roles from the user's groups and parent groups

Effective roles = expand_composites(D ∪ G)
```

Mappings originating from default policies or sync systems still must be traced back to the actual relationships they create. Do not treat the formula as the sole description of every custom provider; its purpose is to force reviews to examine all grant paths.

**Expanding composites** means a composite role brings along its component roles, including across multiple levels. Composites can combine roles across different scopes, so do not inspect only the outermost role name.

### 5.2. Overlapping Grant Paths Do Not Create Stronger Permissions, but Complicate Revocation

For example, An has `course.read` via two paths:

```text
An → direct assignment course.read
An → group course-authors → course.read
```

This role is still the same effective role. However, if an administrator deletes the direct mapping, An still has `course.read` via the group.

Similarly:

```text
An → group authors → composite course.author → course.read
An → group reviewers → course.read
```

Leaving the `authors` group does not necessarily remove `course.read`, because the `reviewers` group still grants that role.

### 5.3. There Is No "Deny Beats Allow" Rule in Basic Role Mapping

Standard role mapping is an additive permission model. Creating a role named `deny-course-edit` or placing a user into a group named `restricted` does not automatically cause Keycloak to remove an existing `course.edit`.

If the system requires deny conditions, scope limits, or separation of duties, they must be modeled and enforced using an appropriate policy mechanism. The application or policy enforcement point must understand that condition; naming a role does not automatically create security semantics.

## 6. Choosing Direct Assignment vs. Via Group

| Criterion | Direct assignment | Assignment via group |
|---|---|---|
| Single individual exception | Easy to represent | May require a separate exception group |
| Standard permission set for many people | Prone to duplication and configuration drift | Convenient for standardization |
| Onboarding and offboarding | Must audit many mappings per person | Managed via membership, still need to audit exceptions |
| Explaining permissions | Simple if few mappings | Must trace parent groups and composites |
| Bulk changes | May require editing many accounts | Editing one group can affect many people |
| Revoking permissions | Easy to miss other grant paths | Easy to miss other groups or direct roles |
| Time-bound permissions | Requires expiration mechanism outside normal mapping | Membership also needs expiration mechanism if required |

A practical convention is using groups for standard permission sets and managing direct assignments as exceptions. This is a governance choice, not a rule enforced by Keycloak. For small systems, direct assignment may suffice; for large systems, groups must also be designed to avoid thousands of incomprehensible groups.

## 7. Designing Groups to Reduce Unintended Privilege Grants

### 7.1. Choose Groups by Explainable Function

Instead of a broad group named `all-staff` holding every permission, you can use:

```text
/permissions/course-readers
/permissions/course-authors
/permissions/course-publishers
```

Each group has an owner, join criteria, and an approved role set. If one person needs to both author and publish, policy can allow joining both groups or require a separation-of-duties check.

Do not place someone into a high-privilege group just to obtain one small role that the group happens to contain. Create a permission bundle tailored to the need or grant a documented exception.

### 7.2. Be Careful with Roles on Parent Groups

Inappropriate example:

```text
/company
│   role: payroll-api:payroll.export
├── /engineering
└── /marketing
```

If users in lower branches receive roles from the parent group, the ability to export payroll data spreads beyond the intended audience. Shared roles on a parent should genuinely be shared permissions of the entire subtree.

### 7.3. Do Not Use Groups as the Sole Tenant Boundary

In a shared realm, a group `/tenants/company-a` can assist in organizing members but does not automatically guarantee every API returns only Company A's data.

A role `invoice.read` only describes the capability to read invoices in the abstract. The API must also check which tenant's invoices, which resources, and under which conditions the user is allowed to read.

If users can edit tenant attributes or join privilege-granting groups themselves, tenant boundaries can be broken. Managing membership of groups holding sensitive roles is itself an authorization activity that must be controlled.

## 8. Performing Operations via the Admin Console

### 8.1. Direct Assignment to a User

Reference workflow:

1. Select the right environment and realm.
2. Search for the user and confirm the identifier, not just matching display names.
3. Open the role mapping area.
4. Filter for the right realm role or client role.
5. Select the role, review composite permissions if any, and assign.
6. Inspect direct roles and effective roles.
7. Verify a new token and application behavior within the requested scope.

Seeing a role in the effective list does not prove it was directly assigned. Distinguish between views showing assigned roles versus inherited or composite roles in your version's UI.

### 8.2. Assignment Through a Group

Reference workflow:

1. Select or create the group according to the approved model.
2. Check parent groups and inherited roles.
3. Assign roles to the group in the role mapping area.
4. Confirm which existing members will be affected.
5. Add users to the group via the permission granting workflow.
6. Verify effective permissions of a representative account.

Adding a role to a group that already has many members is a bulk permission change, even if it is only one click in the UI. Impact scale must be measured by the recipients of the permission, not by the number of admin actions.

## 9. Performing Operations via the Admin REST API

The examples below illustrate request shapes. Hosts and context paths must match the actual deployment. Values in curly braces are placeholders to be replaced with verified identifiers.

### 9.1. Distinguish Client ID from the Client's Internal Identifier

A client can have:

```text
clientId: course-api
id: internal identifier managed by Keycloak
```

Client role-mapping endpoints use the internal identifier at `{client-uuid}`, not the string `course-api` by default.

You can look up the client by `clientId`, then verify the result:

```http
GET /admin/realms/{realm}/clients?clientId=course-api HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Do not blindly take the first element of an unverified query and proceed to modify permissions. The realm, client, and role must match the original request.

### 9.2. Retrieve Details of the Role to Assign

```http
GET /admin/realms/{realm}/clients/{client-uuid}/roles/course.read HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Use the role representation returned by the server to determine `id` and `name`. Role IDs belong to the corresponding realm and configuration store; do not hardcode IDs from a test environment for production. Role names containing special characters must be properly URL-encoded.

### 9.3. Assign a Client Role Directly to a User

```http
POST /admin/realms/{realm}/users/{user-id}/role-mappings/clients/{client-uuid} HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Content-Type: application/json

[
  {
    "id": "<role-id-from-server>",
    "name": "course.read"
  }
]
```

### 9.4. Assign the Same Role to a Group

```http
POST /admin/realms/{realm}/groups/{group-id}/role-mappings/clients/{client-uuid} HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Content-Type: application/json

[
  {
    "id": "<role-id-from-server>",
    "name": "course.read"
  }
]
```

Then, add the user to the group:

```http
PUT /admin/realms/{realm}/users/{user-id}/groups/{group-id} HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
```

### 9.5. Common Operations

| Need | Endpoint shape |
|---|---|
| Assign realm role to user | `POST /admin/realms/{realm}/users/{user-id}/role-mappings/realm` |
| Assign realm role to group | `POST /admin/realms/{realm}/groups/{group-id}/role-mappings/realm` |
| Remove a client role mapping from user | `DELETE /admin/realms/{realm}/users/{user-id}/role-mappings/clients/{client-uuid}` with list of roles to remove in body |
| Remove a client role mapping from group | `DELETE /admin/realms/{realm}/groups/{group-id}/role-mappings/clients/{client-uuid}` with list of roles to remove in body |
| Remove user from group | `DELETE /admin/realms/{realm}/users/{user-id}/groups/{group-id}` |

Removing a mapping is different from deleting a role definition. Do not delete a role from a client to revoke one person's permission, because other users and groups may rely on that same role.

After the operation, read back the state via the UI or appropriate endpoint and confirm effective permissions. A successful response to a write request does not prove tokens in every application have been updated.

The identity executing the API call needs appropriate administrative permissions per the active model. Do not place management tokens in frontend code or grant broad group administration permissions to someone not authorized to change member privileges.

## 10. Effective Roles Do Not Guarantee Presence in Tokens

A common situation is an administrator having assigned a role yet the API still returns `403`. Distinguish:

```text
Role is defined
        ↓
Role is granted and effective for the user
        ↓
Role is within the scope allowed into tokens for the specific request
        ↓
Protocol mapper emits the appropriate claim
        ↓
Application reads the claim and enforces the permission check
```

Role scope mapping, client scope, composite, and protocol mapper settings participate in selecting and representing roles. The `Full Scope Allowed` setting relates to the scope of roles allowed into tokens; it does not automatically assign additional roles the user lacks.

Do not open up every scope just to make a `403` error disappear. Find the exact missing layer and constrain tokens to the client or resource's needs.

### 10.1. OIDC Claim Example

With appropriate mappers and scopes, an access token might contain:

```json
{
  "iss": "https://sso.example.com/realms/learning",
  "sub": "opaque-user-subject",
  "aud": "course-api",
  "realm_access": {
    "roles": ["employee"]
  },
  "resource_access": {
    "course-api": {
      "roles": ["course.read", "course.edit"]
    }
  }
}
```

This is an example of a possible result, not a guarantee that every token always has this structure or role list. Emitted claims depend on configuration and the token request.

The API must verify the token, including signature, issuer, audience, expiration, and applicable conditions before trusting claims. Only then does it check roles in the right `course-api` scope and resource conditions. Do not use an ID token in place of an access token to call an API.

Role claims usually state what permissions a user holds, not fully explain whether a permission came from a direct mapping, a parent group, or a composite. To investigate the grant source, trace configuration and administrative data.

### 10.2. With SAML

Roles can be placed into assertions via mappers and corresponding policies. The Service Provider must read the right attribute, verify the assertion, and enforce permissions. The `realm_access` and `resource_access` claims in the OIDC example do not automatically appear in the same form in SAML.

### 10.3. Group Claims Are a Separate Configuration

If an application needs to receive group paths, an appropriate mapper must be configured. Do not assume all groups and parent groups are emitted into tokens by default.

Think carefully before using group paths as business permissions. Renaming or moving a group can change application behavior if the application relies on those path strings. Stable roles with clear functional meaning usually help decouple organizational changes from the application's authorization contract.

## 11. Revocation Must Address All Grant Paths

### 11.1. Removing a Direct Mapping May Not Be Enough

Requirement: An may no longer publish courses.

Review:

1. Is `course.publish` assigned directly?
2. Does any group grant this role?
3. Does any parent group grant this role?
4. Which composites contain this role?
5. Will default mechanisms, federation, or sync reassign it?
6. How long do issued tokens and cached authorization decisions persist?

If only one mapping is removed while another path remains, the effective permission persists.

### 11.2. Changing Composites Has Broad Scope

If `course.author` contains `course.publish`, removing `course.publish` from the composite can revoke the permission for all principals receiving that composite, not just An.

Conversely, adding a sensitive role to a widely used composite can escalate privileges in bulk. Composites are a tool for reusing role sets, while also being a change point with wide blast radius.

### 11.3. Old Tokens and Caches

Suppose a token issued at 09:00 contains `course.publish`, and at 09:01 an administrator removes every grant path for the role. The old token is not automatically rewritten. APIs performing only local JWT verification may continue accepting permissions in the token until it expires or supplementary revocation mechanisms take effect.

Determine organizational requirements:

- Can revocation tolerate latency equal to the access token lifetime?
- Or must a sensitive operation check near-real-time state?
- Or must sessions be terminated, refresh blocked, and permission update notifications distributed?

Do not assume logging out or changing a role automatically resolves every layer simultaneously. Inspect new tokens, sessions, application permission caches, and refresh flows per actual configuration.

## 12. Migrating from Direct Assignment to Groups

The migration goal is reducing individual mappings without granting extra permissions or losing required ones unexpectedly.

Reference workflow:

1. Inventory current direct mappings and effective permissions.
2. Define standard role sets for each job function.
3. Design groups and inspect roles from parent groups, composites, and default permissions.
4. Compute expected permissions before and after for representative accounts.
5. Pilot on a small group with test accounts or selected users.
6. Add appropriate group memberships.
7. Remove direct mappings already replaced by groups; retain valid exceptions.
8. Compare effective permissions, new tokens, and application behavior.
9. Document exceptions and the next review date.

You can add groups first and remove direct mappings afterward to avoid disruption, provided you have proven the group does not grant extra unintended permissions. A group appearing to carry exactly two roles may still inherit a third role from a parent.

Example before migration:

```text
An:   course.read, course.edit
Bình: course.read, course.edit
Chi:  course.read
```

After migration:

```text
course-authors → course.read, course.edit
course-readers → course.read

An   → course-authors
Bình → course-authors
Chi  → course-readers
```

If An also holds an exceptional publish permission, that permission must be explicitly recorded rather than wiped out by a blanket cleanup of all direct mappings.

## 13. Managing Externally Synchronized Permissions

Groups or roles may be maintained by LDAP, IdP mappers, HR systems, or account provisioning tools. In this case, manual changes may be overwritten by sync or re-granted on the next login.

Determine for each relationship:

- Which source is authoritative?
- When is the relationship updated?
- Are manual additions or removals permitted?
- If a user leaves the organization, which system ensures the permission does not return?

For example, a user is removed from a permission group in Keycloak while still belonging to the corresponding group in the source directory. After sync, membership is restored and the permission reappears. The fix is addressing the authoritative source or changing the approved sync policy, rather than repeatedly deleting a replica manually.

## 14. Auditing and Administrative Access Control

Managing a group that holds roles is managing access permissions. Someone permitted to add members to an administrative group can indirectly grant high privileges, even if they cannot open the role-assignment screen directly.

Control all of the following:

- Who may edit role and composite definitions.
- Who may assign roles to groups.
- Who may add, remove, or move users between groups.
- Who may change parent groups or move a subtree.
- Who may edit mappings from external sources.

Every significant change should log the actor, target object, role scope, reason or ticket ID, and outcome. If using admin event recording, configure appropriate retention and access controls; do not assume all changes always have complete history if the relevant feature has not been enabled.

Periodic reviews should focus on effective permissions and grant sources, not just counting direct roles. Someone with zero direct roles can still hold very high privileges via groups and composites.

## 15. Testing with Realistic Scenarios

| Scenario | Outcome to confirm |
|---|---|
| Directly assign `course.read` | User has effective role and new tokens reflect appropriate configuration |
| Remove direct mapping while group still grants same role | Role remains effective; do not report complete revocation |
| Place user in subgroup | Confirm roles from subgroup and parent groups |
| Add role to parent group | Assess affected branches and members |
| Add role to composite | Confirm all composite recipients have expected permissions |
| User belongs to two permission groups | Permission sets aggregate; lower-privilege group does not create a negation |
| Role granted yet absent from token | Check scopes, mappers, fresh token, and right client |
| Token has role yet API still denies | Check audience, claim location, role name, and resource conditions |
| Revoke role while old token remains | Behavior matches lifetime and revocation design |
| External source sync runs again | Permission does not reappear contrary to governance decision |
| Delegated admin adds members | Cannot use groups to exceed authorized grant scope |
| User has role in tenant A | Cannot read tenant B resources without granted relationship |

An exercise should create two test clients, one realm role, three client roles, and a small group tree. Assign the same role via both direct and group paths, then remove each path one by one. Separately observe mappings, effective permissions, new tokens, and old tokens. Then add a composite to see how one mapping can expand into multiple roles.

The core requirement is always being able to answer two questions: **what permissions does the user currently hold** and **where do those permissions come from**. Direct assignment or via group is just how relationships are managed; authorization quality also depends on role structure, inheritance, token scopes, administrative controls, and how applications enforce permissions on actual resources.