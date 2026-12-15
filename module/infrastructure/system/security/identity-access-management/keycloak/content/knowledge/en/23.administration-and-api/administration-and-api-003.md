# Delegating Administration by User, Group, Client, or Resource

## Goal and Running Scenario

A support team needs to view and handle a set of customer accounts. An application team needs to manage the `billing-portal` client. An automated service needs to assign certain approved business roles. All three require administrative access, yet none require full realm administration.

Keycloak provides broadly scoped administrative roles as well as Fine-Grained Admin Permissions (FGAP) to restrict operations on administrative resources. A sound design must specify who is administering, which operations are allowed, and on which targets.

After this lesson, learners can:

- Distinguish an administrative principal from a managed resource.
- Choose between broad administrative roles and fine-grained permissions.
- Design permissions by user, administrative group, client, and resource set.
- Prevent privilege escalation via role mapping, group membership, or client configuration edits.
- Verify boundaries via both the Admin Console and the Admin REST API.

The content is language- and framework-agnostic. Scope names, UI elements, and FGAP capabilities must be checked against the deployed Keycloak version.

## 1. Keycloak Administrative Permissions Differ from Application Business Permissions

Two layers must be separated:

| Permission layer | Protected targets | Examples |
|---|---|---|
| Keycloak administrative permissions | Users, groups, clients, roles, organizations, and supported admin operations | Allowed to reset an account's password |
| Business API permissions | Application data/actions | Allowed to approve invoices for tenant Acme |

FGAP configuration restricts access through the Admin Console and Admin API. It does not automatically restrict invoice queries in a SaaS database. Conversely, an application's `invoice-admin` role does not automatically confer permission to edit clients or accounts in Keycloak.

A delegation specification should take the form:

```text
Administrative principal S
is allowed to perform operation O
on resource R
within defined realm and conditions C.
```

Example:

```text
Members of group support-acme
may view accounts in the Acme customer set,
may perform approved support actions,
must not modify admin accounts or assign privileged roles.
```

Do not express requirements merely as "grant user management permission", because that phrase leaves the target set and sensitive operations undefined.

## 2. Lock Down the FGAP Model and Version Before Configuring

Keycloak 26.2 introduced FGAP V2 as a supported feature, featuring a centralized permission management model and explicit operation scopes. See [Keycloak 26.2 release](https://www.keycloak.org/2025/04/keycloak-2620-released).

V1 and V2 differ in model; do not mix V1's per-resource Permissions tab instructions with V2's centralized Permissions UI. The upgrade guide notes there is no automatic migration from V1 to V2 due to underlying differences. See [FGAP in Upgrading Guide](https://www.keycloak.org/docs/26.2.5/upgrading/index.html).

Before deploying, document:

```text
Keycloak version and distribution
FGAP V1 or V2, server feature status
Realm with Admin Permissions enabled
Resource types and scopes required
Accounts/groups/service accounts receiving delegation
Broad administrative roles currently assigned directly or inherited
```

Capabilities continue to evolve across releases. For example, fine-grained administrative permissions for Organizations and group-related scopes were added in later milestones. Do not assume every version with V2 supports the full UI of the latest documentation.

## 3. Do Not Use Fine-Grained Permissions to Try to Narrow a Full-Privilege Role

Roles such as `realm-admin`, `manage-users`, `view-users`, or `manage-clients` carry broad scope by definition. FGAP is not an overlay guaranteed to strip away permissions already granted through a corresponding administrative role.

Keycloak documentation states that broad administrative roles can bypass fine-grained permission evaluation; server admins and realm admins are not constrained by those permissions. See [Delegating realm administration using permissions](https://www.keycloak.org/docs/latest/server_admin/#_fine_grained_admin_permissions).

Incorrect example:

```text
Assign manage-users to support-acme.
Create a permission allowing support-acme to manage only Acme users.
Expect Globex users to be blocked by the fine-grained permission.
```

If a broad role already grants management of all users, the expectation above fails. The delegated principal's role and permission set must be redesigned.

Audit inheritance paths as well:

- Directly assigned roles.
- Roles from groups.
- Composite roles.
- Permissions from another account/service account currently used by scripts.
- Login configurations and flows that alter effective roles.

Do not test with a bootstrap/super-admin account and conclude that permissions are bypassed due to a bug. That may be the exact expected behavior of a fully privileged account.

## 4. Distinguish the Delegated Principal from the Target Resource

A user or group can appear on either side of a policy:

| Component | Role in example |
|---|---|
| User `helpdesk-minh` | Principal performing administration |
| Group `support-acme` | Set of administrators receiving the same permission bundle |
| User `customer-lan` | Account being viewed/edited |
| Group `customers-acme` | Target account set to be managed |
| Client `billing-portal` | Client resource that the application team may edit |
| Service account `provisioning-worker` | Automated principal calling the Admin API |

The two groups `support-acme` and `customers-acme` do not serve the same purpose. Selecting the wrong group in a policy can grant administrative permissions to the customers themselves instead of the support team.

```mermaid
flowchart LR
    A[Admin user or service account] --> P[Policy identifying who is delegated]
    G[Admin group or role] --> P
    P --> M[Permission]
    R[Target user, group, client, role, or organization] --> M
    O[Admin operation scope] --> M
    M --> E[Keycloak enforces on Admin Console and Admin API]
```

This diagram is a conceptual model, not an API request structure. A policy only defines a condition; a permission binds that condition to a specific resource and scope.

## 5. Choose How to Identify the Administrative Principal

### 5.1. By Specific User

A User policy suits a small list of administrators or a temporary exception. For example, only `helpdesk-minh` handles a set of users during a migration support window.

An owner, justification, and review milestone are required. If a function is routinely assigned to an entire team, listing individual users across many permissions becomes hard to maintain and revoke consistently.

### 5.2. By Administrative Group or Role

A Group policy can represent a support team; a Role policy can represent a governed responsibility, such as `delegated-support-operator`.

Binding a permission bundle to an administrative group allows adding/removing staff in one place. However, anyone permitted to manage membership of that group can affect who receives the delegation; restrict and audit that operation.

Do not allow a delegated group to edit its own permission configuration or add itself to a higher-privileged group. These relationships must be verified on both the UI and Admin API.

### 5.3. By Client and Service Account

A client can be a managed resource, an application used for login, or an authenticating workload. Keep these three meanings separate.

For automation, a client's service account can act as the principal calling the Admin API and receive appropriate administrative permissions. A `client_id` string in a request does not automatically confer admin rights; the client must be authenticated, the principal identified, and corresponding permissions applied.

If using a Client policy to express an application condition, verify operation and version support. In particular, do not assume every policy type participates in resource list filtering mechanisms.

A straightforward, verifiable design identifies the service account by a specific principal or validly assigned responsibility, then constrains the task's resources and scopes. Do not use a machine token carrying `realm-admin` as a shared credential for every job.

## 6. Resource Scope and Operation Scope Must Be Chosen Separately

A model per current documentation includes administrative resource types such as Users, Groups, Clients, Roles, and Organizations in supported versions.

Operation guidance table:

| Resource | Example operations/scopes to examine | Key distinctions |
|---|---|---|
| Users | `view`, `manage`, `map-roles`, `manage-group-membership`, `impersonate`, `reset-password` | Viewing accounts, editing accounts, and assigning privileges are different needs |
| Groups | `view`, `manage`, `view-members`, `manage-members`, `manage-membership` | Editing group config differs from managing users inside the group |
| Clients | `view`, `manage`, related role-mapping scopes | Managing one client differs from managing all clients |
| Roles | `map-role`, composite/client-scope operations if supported | Which roles may be assigned must be explicitly bounded |
| Organizations | `view`, `manage` per version capability | Managing one organization differs from creating/managing all organizations |

These names are examples from the current model, not an immutable list for every Keycloak release. Verify the full reach of each scope before granting it.

### 6.1. `manage` Is Not a Harmless Label

Managing users or clients can affect identities and token flows. Do not pick `manage` simply to edit one small field without reviewing all operations covered by that scope.

In V2, scopes are designed explicitly; do not assume `manage` automatically grants `view`. Some operations also have dedicated relationships or fallbacks between scopes. For example, password-reset and user-management semantics must be checked for the exact version rather than inferred from names.

If business requirements are narrower than the version's granularity, choose an integration/workflow approach that satisfies the requirement and test the remaining risk. Do not invent a non-existent scope to make a design look clean.

### 6.2. Pick Specific Resources When the Goal Is Local Permission

Allowing the Billing team to manage the `billing-portal` client differs from a permission applying to all Clients. An "all resources" choice can expand scope to clients created in the future.

When scoping resources by group, consider subgroups, users with multiple memberships, and group-tree changes. Creating a new subgroup can alter the target user set if policies/scopes inherit under that model.

## 7. Role Assignment or Membership Changes Require Two-Sided Checks

A permission "allowed to change user Lan's roles" does not answer which roles the administrator may assign. If target roles are unconstrained, a support administrator could grant higher administrative privileges through a user they are allowed to manage.

Mental model:

```text
Allow role assignment when:
- Permitted to perform role mapping on the target account.
- Permitted to assign that exact target role.
- Does not violate system privileged-administration guardrails.
```

Similarly, moving a user into a group requires checking permission on the user and permission to change membership of the target group. Relational scopes are described in [Users, Groups, Clients, and Roles resource types](https://www.keycloak.org/docs/latest/server_admin/#_fine_grained_admin_permissions).

Verification examples:

| Action by `support-acme` | Design expectation |
|---|---|
| Assign approved `invoice-reader` to Acme user | May be allowed if permitted on both sides |
| Assign realm admin role | Blocked |
| Add user to `customers-acme` | Governed by permissions on user and target group |
| Add self to full-privilege group | Blocked |
| Use composite role to pull in privileged roles | Blocked or outside delegated bundle |
| Move customer group under a privileged parent group | Must not serve as a privilege-opening bypass |

Do not inspect only the direct role-assignment endpoint. Group role mappings, composite roles, and membership sync sources are also paths that change permissions.

## 8. Client Management Permissions Must Account for Identity and Token Impact

The `billing-portal` client may contain redirect URIs, client authentication methods, credentials, mappers, and scope configurations. Changing these parts can affect the security of the entire login flow.

A specification for the Billing team should state clearly:

```text
Which clients are managed?
Which changes fall within the team's responsibility?
May they view/rotate credentials?
May they change redirect URIs or web origins?
May they edit mappers/client scopes, per version capability?
May they modify roles/composites or grant permissions to the service account?
```

Do not treat permission on a client as default permission for all related resources. Operations such as managing protocol mappers have separate controls and may vary by version/realm configuration; verify exact behavior.

Between friendly client ID and internal ID, use the exact identifier required by the Admin API. Many `/clients/{id}` routes take the internal resource ID, not the display client ID string such as `billing-portal`.

Example read paths for verification, with object-appropriate placeholders:

```http
GET /admin/realms/workforce/users/{user-id}
Authorization: Bearer <admin-access-token-of-delegated-principal>
```

```http
GET /admin/realms/workforce/clients/{client-internal-id}
Authorization: Bearer <admin-access-token-of-delegated-principal>
```

These requests illustrate only the target resource. Tokens must be obtained through the flow and client configured for appropriate administration; do not take an arbitrary application access token and assume the Admin API will accept it.

## 9. Query and List-Filtering Permissions Must Be Verified Separately

A delegated admin may need to open the Users or Clients section in the console yet see only a subset of resources. The `query-*` roles serve UI query/section capabilities per the model; they do not automatically grant full permission to view and edit all objects.

V2 includes a partial evaluation mechanism to compute viewable resources during queries. Current documentation lists supported policy types for view permissions such as User, Group, Role, and Aggregated with matching components. Do not assume a time, script, or Client policy will filter lists the same way a User policy does.

If a user can be edited directly by ID yet does not appear in search, investigate view permissions, query roles, and filtering policies. Do not fix it by granting realm-wide `view-users` if the goal remains viewing only a small set of users.

Cases to distinguish:

- Listing/searching the resource set.
- Directly reading an allowed object.
- Directly reading a forbidden object.
- Pagination, filtering, and counting.
- Users belonging to multiple groups/organizations.
- Resources from federation sources with version-specific limits.

Do not conclude from a filtered list that every detail or mutation endpoint is likewise properly restricted.

## 10. Process for Deploying a Reviewable Delegation Bundle

A conceptual workflow for V2:

1. Write the principal–resource–operation matrix and mandatory denial cases.
2. Audit and remove broad administrative role paths that conflict with the goal on the delegated principal.
3. Enable Admin Permissions for the realm per deployment capability.
4. Create policies identifying the exact administrative users/groups/service accounts.
5. Create permissions with resource type, specific targets, and needed scopes.
6. Grant minimal query/menu permissions if Admin Console access is required.
7. Evaluate by user, resource type, resource selector, and scope.
8. Log in with the actual delegated admin account to test both UI and Admin API.
9. Record configuration, verification results, and accountable owner.

Example specification matrix, not a Keycloak import configuration:

```yaml
package: support-acme-v1
subjects:
  administratorGroup: support-acme
targets:
  customerGroup: customers-acme
  excludedReferences:
    - break-glass-administrators
intendedOperations:
  - view-approved-customer-accounts
  - approved-account-support-actions
mustDeny:
  - manage-globex-accounts
  - assign-administrative-roles
  - modify-delegation-policies
  - impersonate-without-separate-approval
```

Names under `intendedOperations` are business requirements, not built-in scopes. The design step must map each requirement to real scopes and document remaining limitations.

Do not transfer policy-combination semantics directly from API Authorization Services over to FGAP. Handling of specific permissions, resource-type-wide permissions, and conflicts must follow the FGAP/version model. The Evaluate tool helps explain decisions, but does not replace real request verification.

## 11. Verification Matrix to Catch Over-Permissioning and Escalation

The cases below are implementation criteria, not runs executed against a specific system in this lesson.

| Case | Expected outcome |
|---|---|
| Support user in assigned group views Acme user | Permitted within exact scope |
| Same principal views Globex user | Denied or absent per view contract |
| Query/search/pagination | Does not expose objects or data outside permissions |
| Has `manage` without `view` per config | Matches version semantics; does not auto-grant `view` |
| Assign approved business role | Succeeds only with permission on both user and target role |
| Assign privileged role directly or via group/composite | Blocked outside delegation bundle |
| Edit assigned client | Only operations within genuinely granted permissions |
| Switch to another team's client ID/UUID | Blocked |
| Edit mappers or out-of-target redirects | Governed by designed controls; not permitted by default |
| Account still inherits `manage-users`/`realm-admin` | Broad scope detected and model fixed before signing off |
| Remove user from admin group | Administrative rights revoked per published token/session lifecycle |
| Service account calls Admin API | Has only resources/scopes of assigned task |
| UI hides action but API is called directly | API still blocks unauthorized operation |
| Change group hierarchy or upgrade Keycloak | Regression suite preserves exact delegation scope |

Inspect both the request result and post-operation state. An error response after the account has already been modified fails the protection goal.

## 12. Operating and Reviewing Delegated Permissions

For human administrators, apply appropriate authentication policies such as MFA and session controls commensurate with sensitivity. For automation, use dedicated service accounts, managed credentials, and clearly scoped permissions.

A delegation bundle should include:

- Owner and business justification.
- List of principals/groups receiving permissions.
- Resources, scopes, and privileged exclusions.
- Review milestone or end-of-need date.
- Auditing of role, membership, client, and permission changes.
- Revocation plan covering related tokens/sessions/caches.

Do not log client secrets or bearer tokens. Audits must show who executed, via which client under trusted context, which resource was affected, the operation, and the outcome.

When multiple people need the same permission bundle, reusing a group/role-based policy can be easier to audit than creating thousands of individual exceptions. However, still restrict who can modify membership of the permission-granting group, because that operation is itself a privileged administrative path.

Delegation is effective when a principal can perform the assigned job without opening paths to self-escalate or affect unrelated resources. Users, groups, and clients represent permission recipients or targets; specific resources and operations form the boundary that Keycloak must enforce and verification suites must confirm.