# Admin Roles and the Principle of Least Privilege

Keycloak administrative permissions can change how users log in, which permissions applications receive, and which identity sources are trusted. Therefore, an account that only needs to support users should not be granted permission to modify an entire realm; a job syncing a single client should not become an administrator of the whole system.

The **principle of least privilege** requires granting only the capabilities needed for the task, on the right resources, within the right scope and duration. Applying this principle in Keycloak requires understanding broad admin roles, inherited permissions, and fine-grained administrative authorization mechanisms.

This lesson references Keycloak 26.8.2 and applies to the Admin Console, Admin REST API, CLI, and cross-platform automation. The content does not depend on Java or Spring.

## 1. Administrative Permissions Differ from Application Usage Permissions

A business role such as `course-manager` may allow managing courses in a product. It does not automatically grant permission to modify users, clients, or Keycloak configuration.

Conversely, a Keycloak admin role can affect the identity platform even when the holder has no business permissions in the application. For example, modifying a client mapper or identity provider can alter the tokens or authentication sources that the application trusts.

| Permission type | Affected resources | Examples |
|---|---|---|
| Application role | Product features or data | Approving course content |
| Keycloak admin role | Identity administration resources | Viewing users, editing clients, configuring realms |
| Fine-grained admin permission | Restricted scope of administrative resources/operations | Managing only one client or one group of users |
| Infrastructure permission | Servers, databases, secrets, deployments | Changing runtime configuration or reading underlying data |

The role name `admin` in an application is not synonymous with `admin` in the `master` realm. When documenting permission grants, explicitly specify the realm, the client containing the role, and the recipient principal.

## 2. Three Administrative Levels to Distinguish

According to Keycloak documentation, the key levels include:

| Level | Typical permission | Scope |
|---|---|---|
| Server administrator | `admin` in the `master` realm | Administers multiple realms on the server per this grant |
| Realm administrator | `realm-admin` of the target realm | Full administration of resources and operations in that realm |
| Delegated administrator | Appropriate fine-grained administrative permissions | Only the permitted resources and operations |

Server administrators and realm administrators are not restricted by fine-grained permissions created for delegated admins. This model is described in [Managing access to realm resources](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_realm_management).

### 2.1. The `master` Realm Is a Scope to Keep Tight

The `master` realm has server-level administrative capabilities and mechanisms for granting administrative access to specific realms. Do not use a server-wide admin account as the default automation account merely because it worked during initial testing.

A task serving only `learning-prod` needs permissions scoped to that realm. Calling an API with a target realm path does not automatically reduce the privileges of a more privileged token.

### 2.2. Separate Realms Do Not Eliminate All Shared Risks

Administrative permissions for realm A should not automatically become permissions for realm B under normal configuration. However, if two realms share a deployment, infrastructure permissions or server privileges remain another boundary that must be governed.

Do not use role controls in the Admin Console as proof that someone with permission to read the database or manage all secrets is similarly restricted.

## 3. Common Administrative Roles

Each realm has a built-in `realm-management` client containing client roles for realm administration. The list and usage are covered in [Dedicated realm admin consoles](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_per_realm_admin_permissions).

| Role group | General purpose | What to check before granting |
|---|---|---|
| `query-users`, `query-groups`, `query-clients`, `query-organizations` | Corresponding query/section capabilities in the admin UI | Not identical to permission to view all data; results still depend on permission mechanisms and version |
| `view-users`, `view-clients`, `view-realm` | Ability to view corresponding resources | Viewing scope may be broader than a single group or tenant |
| `manage-users` | Manage users | May go far beyond a narrow read or support need |
| `manage-clients` | Manage clients | Client configuration can affect redirects, tokens, credentials, and integrations |
| `manage-identity-providers` | Manage external identity sources | Affects trust, brokering, and identity mapping |
| `manage-organizations` | Manage organizations per role scope | Not restricted by default to organizations the admin is a member of |
| `manage-realm` | Manage realm configuration | Must review impact on authentication and shared policies |
| `view-events`, `manage-events` | View/manage events per corresponding capability | Audit data contains sensitive information and must be preserved |
| `impersonation` | Ability to act under a user's identity per product mechanism | Scope and attribution must be defined separately |
| `realm-admin` | Very broad set of realm administrative permissions | Not the default fix for a missing-permission error |

This table describes purposes, not a minimal permission list for every endpoint. A specific operation may require a combination of permissions and conditions; verify against the API of the exact version in use.

`view` does not mean zero risk either. Viewing users or events can expose personal attributes, identity links, or activity data that a support role does not need to read across the entire realm.

## 4. Effective Permissions Can Come from Multiple Paths

A user or service account can receive permissions via:

```text
Directly assigned roles
    + Roles from groups and applied group relationships
    + Roles implied via composite roles
    + Mappings from identity sources per configuration
    -> Effective permission set to evaluate alongside client/token and endpoint
```

This is a diagram of permission-granting paths, not a formula replacing all of Keycloak's verification mechanisms.

### 4.1. Composite Roles Simplify Configuration but Can Hide Privileges

A composite named `support-team` might contain `view-users`, yet accidentally also contain `manage-users` or another administrative composite. Evaluating by a composite's display name is insufficient; child roles must be expanded.

When modifying a shared composite, every principal receiving that composite can be affected. Adding a powerful role to a composite to help one person can expand privileges for an entire group.

### 4.2. Removing a Direct Role Does Not Guarantee Revocation

If the user still receives that role via a group or composite, the permission persists. Revocation procedures must trace the actual assignment source and verify via API capabilities after appropriate token/session handling.

Default roles or mappers that may re-grant permissions on the next login/sync must also be reviewed. Removing a role today has no lasting effect if an authoritative source re-assigns it tomorrow.

### 4.3. Client Scopes and Token Types Also Matter

A role assigned to a user/service account does not automatically prove that every token requested from every client can exercise that permission. Client scopes, role scope mappings, and corresponding evaluation mechanisms can restrict the usage context.

Conversely, do not conclude a lack of permission merely because a token does not display a claim in a familiar shape; the version or client may use a different token type and authorization lookup mechanism. Tokens are diagnostic data within their contract; the decisive check remains endpoint behavior under the actual configuration.

Never edit JWT payloads or inject role strings into requests to grant permissions. Role mappings and policies must be modified through authorized administrative interfaces.

## 5. Fine-Grained Admin Permissions Help Restrict Resources

Broad admin roles are convenient for dividing work by job type, but are often insufficient when you need "manage only users in group A" or "update only client X". Fine-grained admin permissions — FGAP — allow expressing conditions by resource and operation as supported by the version.

FGAP serves Keycloak administrative operations via the Admin Console and Admin API. It does not automatically create permissions on courses, invoices, or application-specific data.

### 5.1. Do Not Grant a Broad Role Expecting FGAP to Narrow It

A common design mistake:

```text
Goal: manage only client learning-portal
Configuration:
    - grant manage-clients at realm level
    - add permission only for learning-portal
False expectation: fine-grained permission will automatically block all other clients
```

According to Keycloak documentation, the relevant broad admin roles can bypass the FGAP mechanism for those resources. Therefore, unnecessary broad permission-granting paths must be reviewed and removed before relying on fine-grained permissions. See [Delegating realm administration using permissions](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_fine_grain_permissions).

Do not assume a rule that "a fine-grained deny always overrides every admin role". Privileged server/realm admins are not targets that delegated permission restrictions automatically narrow.

### 5.2. View, Manage, and Specialized Scopes Are Not Synonymous

In the referenced current FGAP model, administrative scopes are independent; `manage` does not automatically imply `view` by a general transitive rule. Some resource types also have dedicated scopes for role mapping, group membership, password reset, or impersonation.

Select the exact capability for the actual requirement and inspect relationships at both ends of an operation. For example, changing group membership may involve both the user and the target group. Do not fix a UI display issue by granting full administrative permissions just because items did not appear in the UI.

FGAP versions differ significantly. Configurations must be checked against the running Keycloak version rather than taking an old FGAP example and assuming policies and scopes retain the same semantics.

## 6. Start from the Task, Not from the Role List

A permission grant request should look like:

```text
Principal: helpdesk-lan
Task: view support details and handle passwords for users in assigned group
Resources: identified user set in learning-prod
Scope space: realm learning-prod
Permission source: designed roles/FGAP
Duration and owner: recorded in governance process
```

Constraints are part of the task, not an afterthought added after powerful privileges have already been granted.

### 6.1. Helpdesk

If the need is only to support a subset of users, evaluate appropriate viewing permissions and corresponding reset capabilities, restricted by resource if required. Do not automatically add impersonation, client management, or realm modification.

Resetting credentials is a powerful operation because it affects account access. Identify which sensitive users fall outside routine support scope and how that policy is verified.

### 6.2. Deployment Automation

If a pipeline only needs to update an assigned client, use a dedicated machine identity and scope matching that client. Do not let the pipeline manage users or identity providers if the task does not require it.

Modifying redirect URIs, mappers, or client scopes can alter application security boundaries. "Edit client only" is still an administrative permission that must be evaluated, not a low-impact configuration task by default.

### 6.3. Audit and Observability

An event-reading identity needs appropriate scope and data access; it does not need permission to delete events or change logging configuration merely to generate reports.

If tenant-filtered data is required, confirm that the actual API/permissions enforce that exact boundary. Do not grant realm-wide read access and rely on a reporting UI to hide out-of-scope data.

## 7. Privilege Escalation Paths to Review During Delegation

Evaluate capabilities by their end outcome, not just the endpoint name.

| Granted capability | What must be analyzed |
|---|---|
| Assign roles to users or groups | Can they assign a stronger role than needed or assign to themselves? |
| Edit composite roles | Could this cause multiple accounts to gain extra permissions via the composite? |
| Manage group membership | Does the target group carry administrative or sensitive permissions? |
| Reset credentials/impersonation | Can they take control of or access identities outside scope? |
| Edit clients/mappers | Can they change where tokens are returned or alter permission claims? |
| Edit IdPs | Can they alter identity sources, mappings, or credential destinations? |
| Edit administrative policies | Can they expand the set of permitted resources for themselves? |

Keycloak versions have dedicated protective controls for sensitive operations. However, deployment teams still need to verify the granted scope on the exact version and avoid overlooking an indirect path merely because the initial permission sounds narrow.

If a delegated admin is permitted to manage group members, yet that group holds strong admin roles, adding members becomes a privilege-granting operation. Permissions at both layers must be designed together.

Do not grant ability to modify the very policy used to constrain that principal without a dedicated control model. Separating policy managers from task executors generally makes boundaries easier to verify.

## 8. Human and Automation Identities Require Different Management

### 8.1. Human Administrators

Use individually accountable accounts with appropriate authentication protections, such as policy-required MFA. Do not share a single admin account across a team when you need to know who modified configuration.

Separate daily work from emergency privileges when operational requirements call for it. A break-glass account must be protected, monitored, and used only under a defined procedure; it should not become an everyday convenience.

Temporary permissions need a real elevation/revocation mechanism. Do not assume a Keycloak role expires automatically just because a ticket says "grant for two hours" without an enforcement mechanism or revocation workflow.

### 8.2. Service Accounts

Each automation group with a distinct scope should have an appropriate identity for independent authorization, rotation, and auditing. Do not use a personal admin account and password to run cron jobs or pipelines.

When using a service account to call the Admin REST API, administrative roles are assigned to the client's service-account user per Keycloak's mechanism. Client credentials and administrative permissions are two separate aspects to manage: having valid credentials does not imply administrative authorization, while leaked credentials for an overly privileged client can cause massive impact.

Do not place administrative tokens or service account credentials in a frontend. A multi-tenant backend must also verify caller permissions before using its own strong administrative identity to act on their behalf.

## 9. A Verifiable Permission Granting and Review Process

A reference process:

1. List the operations to be performed along with target resources.
2. Select the appropriate human or service account identity.
3. Inspect existing permissions across all sources before adding new ones.
4. Select version- and scope-accurate roles/FGAP; avoid unnecessary broad roles.
5. Review clients, token scopes, and corresponding UI/API access paths.
6. Verify both allowed operations and operations that must be denied.
7. Record the owner, justification, review deadline, and revocation method.
8. Monitor audit logs after permissions enter real use.

When the UI reports insufficient permissions, do not iterate in a loop of "add roles until the error goes away." Identify the rejected request and the exact missing capability. A query role to show a section, view permission to see resources, and permission to modify resources may be separate layers.

### 9.1. Record Decisions by Capability

A conceptual configuration record might look like:

```json
{
  "principal": "client-sync-learning-portal",
  "realm": "learning-prod",
  "purpose": "sync-assigned-client-configuration",
  "target_clients": ["learning-portal"],
  "approved_capabilities": ["view-target-client", "update-approved-settings"],
  "owner": "identity-platform-team",
  "review_policy": "per-organization-cycle"
}
```

The capabilities in the example are design language, not Keycloak roles or scopes that can be created by submitting this JSON as-is. During implementation, they must be mapped to real permissions and verified at the endpoints.

## 10. Verify Both Allowed and Denied Cases

Merely being able to log into the Admin Console does not prove permissions are configured correctly. Exercise the actual execution path using the restricted identity itself and a token issued via the intended flow.

Example illustrative read request:

```http
GET /admin/realms/learning-prod/users/{user-id}
Authorization: Bearer <ACCESS_TOKEN_OF_TESTED_IDENTITY>
```

Verify endpoint contracts and permissions against the [Keycloak Admin REST API](https://www.keycloak.org/docs-api/26.8.1/rest-api/). Do not use a fully privileged account's token to test in place of the delegated account.

A verification matrix for helpdesk might include:

| Case | Expected outcome per design |
|---|---|
| View user within support scope | Permitted with exact needed data |
| View user outside scope | No out-of-contract data exposed |
| Reset credentials within assigned scope and conditions | Permitted |
| Assign administrative role to self | Denied |
| Add self to privileged group | Denied if outside task |
| Edit client or authentication flow | Denied |
| Change target realm in request | Does not grant permissions in another realm |
| Call API directly instead of clicking UI | Same controls enforced |

Also test search/list APIs alongside detail endpoints. A screen not displaying a user does not prove a search endpoint or another endpoint cannot return that information.

If permissions depend on groups/composites, test changes to inheritance relationships as well. If multiple clients are used to obtain admin tokens, test with the exact scope-restricted client and the actual operational flow's client.

## 11. Permission Revocation and Post-Change Observation

Revocation must address the real assignment source: direct roles, groups, composites, mappers, or sync sources. Then examine token/session mechanisms and how long it takes integrations to reflect changes.

Do not assume removing a role immediately invalidates all issued tokens and all cached results in other components. For emergency lockdown needs, a designed and tested procedure is required at all relevant enforcement points.

Enable appropriate auditing to track actor, resource, operation, timestamp, and outcome. Changes to role mappings, privileged group memberships, clients, IdPs, or administrative policies are events requiring investigative visibility.

Do not log bearer tokens, client secrets, or credentials. If storing representations of admin operations, evaluate what sensitive data may accompany them and restrict read access.

Periodically review ownerless identities, unused service accounts, unrevoked temporary roles, and composites whose contents have changed. A permission configuration that was minimal at creation can become overly broad after multiple edits.

## 12. Mistakes to Avoid

| Mistake | Consequence |
|---|---|
| Using `master` admin for every script | One leaked credential can compromise multiple realms |
| Granting `realm-admin` as a quick fix for 403 | Expands privileges beyond the task and defeats delegated boundaries |
| Granting a broad role then adding narrow FGAP | May leave a bypass path via the broad role |
| Inspecting only directly assigned roles | Misses groups, composites, or mappers re-granting permissions |
| Equating read-only with non-sensitive | User/audit data gets read beyond operational need |
| Testing only through the UI | Misses direct API or search endpoints |
| Ignoring the target group when granting membership permissions | Can open a privilege acquisition path via groups |
| Using one service account for many tasks | Hard to scope, rotate, and attribute accountability |

Least privilege is achieved when operations teams can explain which principal can perform which operation, on which resource, for what task, and how it is revoked. In Keycloak, that requires understanding admin role scopes, inheritance paths, and FGAP, then verifying them against actual API and admin console behavior.