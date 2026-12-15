# System-Wide Administration Differs from Single-Realm Administration

## 1. "Admin" Must Always Be Paired with a Scope

In Keycloak, an identity may manage an entire environment, manage a single realm, or perform only a limited business operation. If all of those identities are referred to generically as "admin", operations teams can easily grant overly broad permissions or misunderstand the impact of an action.

At least four layers must be distinguished:

| Layer | Managed target | Examples |
| --- | --- | --- |
| Infrastructure administration running Keycloak | Processes, containers, servers, network, databases, deployment configuration | Upgrades, TLS configuration, database backups |
| Cross-realm Keycloak administration | Realms and corresponding administrative permissions in the system | Creating realms, granting target realm administration permissions |
| Single-realm administration | Identities and IAM configuration within the assigned realm | Managing clients, users, roles, and IdPs of the realm |
| Application business administration | Application data and functionality | Warehouse administration or invoice approval |

These layers may relate to one another, but they do not automatically substitute for each other. Someone with an application admin role is not necessarily permitted to call the Admin REST API. A realm admin also does not automatically have permission to change listening ports, access the operating system, or modify the server's database configuration.

Conversely, someone with permission to read the database, secrets, or deployment files can cause huge impact without holding a single administrative role in Keycloak. Both in-product permissions and infrastructure permissions must be governed.

## 2. A Realm Is a Logical Administrative Boundary

A realm contains identity resources and related configuration such as:

- Users and attributes managed under the corresponding model.
- Clients, client scopes, and protocol mappers.
- Roles, groups, and role mappings.
- Identity providers, user federation, and authentication flows.
- Token policies, sessions, events, and IAM capabilities of the realm.

Example:

```text
Keycloak deployment
  master
  workforce
  customer-a
  customer-b
```

Administering `customer-a` does not by default grant permission to administer `customer-b`. Having the same username or role name in two realms also does not make the two identities or two permissions the same.

Each OIDC realm has its own issuer according to the URL configuration, for example:

```text
https://sso.example.com/realms/customer-a
https://sso.example.com/realms/customer-b
```

However, multiple realms may share the same process, cluster, database, network, and operational resources. A realm is not automatically physical isolation or an independent server.

A federation or IdP configuration may also access shared external systems. When granting permission to modify that configuration, the permissions of the external credentials used by the configuration must also be considered.

## 3. The Special Role of the `master` Realm

`master` is a realm with a special role in Keycloak administration. Identities granted appropriate permissions here can administer multiple realms or perform supported system-administration capabilities.

Two roles that commonly need to be distinguished in `master` are:

| Role | General meaning |
| --- | --- |
| `admin` | Very broad Keycloak administrative permission across realms |
| `create-realm` | Allows creating realms according to supported mechanisms |

Permission to create a realm is not a harmless capability: it involves the lifecycle of new realms, management permissions over created realms, and shared resources. Grant it only when genuinely needed.

Not every account in `master` automatically has system-wide privileges. Permissions come from roles and related authorization mechanisms, not merely from the account existing in `master`.

Nor is an account with username `admin` in an arbitrary realm a system-wide administrator. A username does not define privileges.

`master` should be governed as a privileged administrative domain. Do not use it as the default choice for business application identities simply because that realm exists upon installation.

## 4. Where Do Realm Admins Live and What Can They Do?

In a standard realm, administrative permissions are typically represented by client roles belonging to the built-in client `realm-management`.

Example:

```text
Realm: customer-a
Client containing admin roles: realm-management
Broad role in realm: realm-admin
```

`realm-admin` is a very broad administrative composite role within the realm scope in Keycloak's model. It is not automatically server-wide administration or permission across all other realms.

Smaller roles may allow viewing or managing specific groups of resources, such as users, clients, or realm configuration. Select roles by task instead of defaulting to `realm-admin` for every integration.

A realm admin with broad permissions can still cause severe impact within their own realm: changing login sources, modifying mappers, adding administrators, altering flows, or affecting accounts. "Only one realm" does not mean low risk.

If using fine-grained administrative permissions, verify the version, endpoint scope, and evaluation behavior. Do not assume that every broad administrative role will automatically be narrowed by a narrow policy.

## 5. Target Realms Can Be Administered from `master` Without Granting System-Wide Access

An identity in `master` can be granted administrative permissions corresponding to a target realm under Keycloak's administration model. That enables designing an identity permitted to administer a subset of realms without holding full `admin` privileges.

Distinguish between:

```text
Identity resides in master
        does not automatically equal
Permission to administer all realms
```

And:

```text
Identity resides in customer-a
        does not automatically equal
Permission to administer customer-a
```

Inspect effective roles and where roles are granted. In `master`, the administrative resources or clients corresponding to a target realm follow a different mechanism than looking at `realm-management` roles inside a regular realm. Inspect the actual configuration rather than picking a same-named role elsewhere.

The appropriate model depends on operational organization:

- A customer team managing a single realm can use an identity in that realm.
- A centralized operations team may need an identity restricted to a set of assigned realms.
- Only a few people or special workloads need broad system-wide privileges.

Do not use a broad identity simply to avoid configuring properly scoped permissions.

## 6. Comparison Table of Common Tasks

| Task | Scope to examine | What must not be inferred |
| --- | --- | --- |
| Manage `customer-a` users | User administration permissions of the target realm | Application admins or admins of another realm are not automatically allowed |
| Edit clients in `customer-a` | Corresponding client management permissions | Having permission to view users does not imply permission to edit clients |
| Edit authentication flows of `customer-a` | Authentication configuration permissions for the assigned realm | Does not automatically affect all other realms legitimately |
| Create a new realm | Realm lifecycle permissions at the scope supported by Keycloak | `realm-admin` of one realm does not normally grant permission to create another realm |
| Administer multiple realms | Set of permissions corresponding to target realms or system-wide privileges | Existing in `master` is insufficient without granted permissions |
| Change cluster or database configuration | Deployment operations permissions | A role in the Admin Console is not an operating system permission |
| Administer application data | Application business policies and permissions | Business roles do not automatically become Keycloak permissions |
| Delete or restore a realm | High-impact lifecycle operations requiring proper permissions and platform guardrails | Do not infer from permission to edit one resource that all realm lifecycle operations are allowed |

For destructive operations, clearly verify endpoint conditions and the behavior of the deployed version. Do not use a production environment to test whether a role can delete a realm.

## 7. Where Is the Token Issued, and Which Realm Is the API Administering?

Two paths play different roles:

```text
/realms/<issuer-realm>/protocol/openid-connect/token
/admin/realms/<target-realm>/...
```

The first path concerns the realm issuing the token. The second path specifies the target realm of the administrative operation.

Example for a limited administrative service account in `customer-a`:

```http
POST /realms/customer-a/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=customer-a-directory-reader&client_secret=<secret>
```

Then:

```http
GET /admin/realms/customer-a/users?first=0&max=20 HTTP/1.1
Host: sso.example.com
Authorization: Bearer <access-token>
```

Successfully obtaining a token does not prove permission to read the user list. The service account must be granted the right role, and the token must reflect the required permissions per configuration.

If the target realm is changed to `customer-b`, the API must re-check permissions against `customer-b`. It must never be inferred that because a caller can call one realm, it can call every realm.

A token from `master` can administer a target realm if granted appropriate permissions. Therefore, one also cannot apply a simplistic rule that the issuer realm must always equal the target realm for every administrative flow. Use the permission mechanisms supported by Keycloak instead of inventing an incorrect assumption.

## 8. Admin Console Is a UI; Admin REST API Is Another Execution Path

Admin Console helps users operate and may display only realms or features matching their permissions. However, protection cannot rely solely on hiding menus.

A caller can directly invoke:

```http
GET /admin/realms/customer-b/users HTTP/1.1
Host: sso.example.com
Authorization: Bearer <token-of-a-limited-admin>
```

Keycloak must reject this if the identity lacks permission on that realm or resource. Direct API testing helps prove this boundary.

Similarly, a custom-built admin portal should not hold a system-wide token and forward any path requested by a user. The portal must verify the actor, target realm, action, and data before using a service identity.

Switching realms in a dropdown is only a context selection. Permissions must be checked against the actual realm on every operation, regardless of which screen the user selected previously.

## 9. Least Privilege by Job Function

An operational design may separate identities:

| Identity | Need | Permission direction |
| --- | --- | --- |
| Support staff | View accounts in a single realm | Required read permissions; do not default to `realm-admin` |
| Sync process | Read or update a business dataset | Dedicated service account, appropriately restricted endpoints and data |
| Application integration team | Manage assigned clients | Client scope matching supported authorization capabilities |
| Realm owner | Manage IAM for one realm | Corresponding realm permissions, still requiring controls on sensitive actions |
| Platform administration team | Lifecycle of multiple realms | Required multi-realm permission set or tightly governed broad permissions |
| Infrastructure team | Deployment and recovery | Permissions on operational tools, secrets, and appropriate infrastructure |

Do not share a single generic admin account across everyone. Separate personal and workload identities for individual attribution, revocation, and credential rotation.

An individual can have a daily-use account and a privileged identity for administrative work. Workflows and authentication mechanisms should match the risk level.

For automation, prefer explicitly authorized machine identities rather than storing a system-wide admin password in scripts. Client secrets or keys must reside in a secret management system, not in source code, terminal history, or logs.

## 10. Protecting the Administrative Domain and Recovery Paths

Identities with broad privileges need commensurate authentication and lifecycle governance policies, such as MFA, strict role management, and periodic review.

Design a recovery path for when an IdP, federation, or authentication flow configuration locks administrators out of login. If all administrative identities depend on the exact identity source that was just misconfigured, operational access can be locked out of the system itself.

An emergency mechanism must have an owner, credential protection, and a testing procedure. Do not let it become an everyday convenience account without auditing.

The initial bootstrap account only serves to bring the system into an administrable state during deployment. After establishing appropriate operational identities, handle bootstrap lifecycle and privileges according to the version's mechanisms; do not leave initial credentials usable indefinitely.

Familiar realm or account names are no substitute for checking actual roles. When evaluating permissions, examine direct roles, composite roles, groups, and all related permission-granting paths.

## 11. Application Administration Differs from Keycloak Administration

A token may contain:

```json
{
  "resource_access": {
    "inventory-api": {
      "roles": ["admin"]
    }
  }
}
```

This `admin` role belongs to the business domain of `inventory-api`. It does not by itself allow creating realms, editing users, or managing Keycloak.

If the application needs to perform IAM operations, a dedicated design is required:

1. Identify which business operation the user is requesting.
2. Verify the user's permissions and data scope.
3. Execute the operation using an identity or flow granted appropriate administrative permissions.
4. Record both the actor and the executing identity.

Do not map every application admin to `realm-admin` just to make a member-management feature work. A business operation such as inviting a member can be far narrower than administering an entire realm.

If multiple tenants share one realm, realm admin typically has a broader scope than an organization admin. Having an organization claim does not automatically narrow already-granted realm administrative roles.

## 12. Audit Must Record Both Actor and Target Realm Accurately

For multi-realm administration, distinguish the realm holding the administrative identity from the affected realm.

Example:

```text
Actor realm: master
Actor: platform-operator
Target realm: customer-a
Action: update assigned client
```

The trail must be sufficient to determine who did what, on which realm, using which identity, and with what result.

If a portal or job uses a service account, portal-layer auditing must retain the initiating actor. Do not only see a single service account for every operation without knowing where the request originated.

Admin Events can help track administrative activity, but actual event coverage must be verified. Do not assume every read or every infrastructure action appears in the same log source.

Operational logs, deployment configuration changes, secret store access, and database activity belong to different observability layers. Correlate them as needed for investigation without logging tokens, passwords, or unnecessary sensitive data.

## 13. Backup and Recovery Also Have Separate Scopes

An incident in one realm does not automatically mean the entire shared database must be restored. A broad restore can impact other realms operating normally.

Conversely, a realm configuration export is not automatically a complete backup of the entire environment, infrastructure, session data, and all external dependencies.

When designing recovery, you must know:

- Which data is realm-scoped and which data is shared.
- Which secrets, keys, and configurations must be protected and restored.
- The impact of changes to IDs, issuers, clients, and identity links.
- How to re-verify applications after recovery.
- Who is authorized to perform the operation and who is responsible for validating the result.

Treat exports and backups as data that may contain sensitive information. Permission to download them is also a capability requiring governance, not an ordinary read operation.

## 14. Permission Boundary Testing Matrix

Prepare at least two regular realms and identities with different permissions in a test environment.

| Test case | Expected result |
| --- | --- |
| Limited admin of `customer-a` calls permitted API in `customer-a` | Succeeds within exact scope |
| Same token calls `customer-b` resource | No unauthorized access or modification |
| Regular account in `master` calls admin API | Does not automatically hold permissions merely by being in `master` |
| Holder of business admin role calls Admin REST API | Does not automatically hold Keycloak administrative permissions |
| Read-only service account attempts write operation | Denied with no side effects |
| Identity assigned a subset of realms | Administers only the granted realms |
| Identity with system-wide privileges in lab | Has expected capabilities, yet still not operating system privileges |
| Revoke administrative role | Effective behavior matches designed token and cache mechanisms |
| Call API directly, bypassing Admin Console or portal | Same permission limits enforced |
| Role changed via composite or group | Effective permissions reviewed and re-tested |

Use a fresh token after role changes to test the current authorization configuration. If revocation needs to be evaluated, test existing tokens separately and measure actual behavior; do not mix these two objectives.

Inspect data and before/after side effects. An HTTP error alone does not prove an operation did not occur if the server mutated state before returning the error.

## 15. Questions to Answer Before Granting Permissions

1. Does this identity manage infrastructure, multiple realms, a single realm, or only an application business domain?
2. Are the identity's realm and the target realm the same realm?
3. Where does the broadest permission come from, including composites and inheritance?
4. Can narrower permissions or a dedicated identity be used for automation?
5. Which operations affect login sources, tokens, or shared resources?
6. Is there evidence that the API rejects out-of-scope realms and resources?
7. How are permission revocation, auditing, and recovery performed?

Administrative boundaries must be described in terms of actual resources and capabilities. `master` supports Keycloak administration at a special scope; realm roles manage the corresponding IAM domain; infrastructure permissions and application business permissions are separate layers. Keeping these layers distinct enables accurate privilege assignment and proper impact assessment for every change.