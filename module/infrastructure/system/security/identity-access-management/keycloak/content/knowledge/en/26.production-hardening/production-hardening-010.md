# User Attribute Permissions and Limiting Self-Assigned Privileges

## Goal and Scope

An attribute such as a display name may be user-editable. An attribute such as `tenant_id`, employee status, or admin privilege level needs a trusted source. If these two data groups are managed identically, profile updates can become a self-privilege-escalation path.

In the **Production Hardening** chapter, this lesson helps you:

- Distinguish profile data, identity data, and authorization-impacting data.
- Configure User Profile view/edit permissions for user and admin contexts.
- Restrict unmanaged attributes, mappers, and indirect update paths via backends, LDAP, or IdPs.
- Prevent users from changing their tenant, assigning roles, joining privileged groups, or declaring entitled states.
- Verify stored values, issued claims, and actual API authorization after changes.

Examples use Keycloak for a multi-tenant learning platform with students, instructors, support staff, and administrators. Principles apply to general security, independent of application language or framework. Attribute names and payloads below are illustrative.

## 1. Attributes Are Not Automatically Permissions, Yet Can Become Authorization Inputs

### 1.1. Classification by Impact

| Data group | Examples | Appropriate update source |
|---|---|---|
| Profile preferences | Display name, language, timezone | User self-service with format and size bounds |
| Identity / contact | Email, username, phone number | Per verification and account-linking policy |
| Organizational relationships | Employee ID, tenant, official unit | HR system, administration, or trusted approval workflow |
| Access privileges | Roles, groups, entitlements, admin scope | Explicitly authorized privilege-granting functions |
| Authorization-impacting business state | Subscription tier, verified-instructor status | Owning business service, never self-declaration |
| Sensitive records | Moderation records, internal notes | Only people and systems with matching purpose/permissions |

Never assess risk solely from field names. `department` looks like profile data, yet becomes authorization data if an API approves expenses when `department=finance`. Once data is used for authorization decisions, protect its creation source and every modification path.

### 1.2. Indirect Privilege-Escalation Paths

Flawed design example:

```text
User self-edits attribute access_level = admin
    -> protocol mapper puts access_level into access token
    -> API sees access_level = admin and grants administration
```

The token can be completely validly signed by Keycloak. The flaw lies in the data source used to populate the claim; the attacker never needs to tamper with the JWT signature directly.

Another example:

```text
User self-edits department = teaching
    -> sync job adds user to group instructors
    -> group carries grade-editing role
    -> user gains new privileges
```

Renaming `department` to an obscure name does not fix the issue. You must block self-editing or stop deriving permissions from untrusted data.

### 1.3. Real Roles vs. Role-Named Attributes

A user attribute named `roles`, `is_admin`, or `groups` does not automatically become standard Keycloak role mappings or group memberships. However, a mapper, extension, or application might interpret it as authorization.

Conversely, real roles can arrive from multiple paths: direct assignment, groups, composite roles, mappers, or configured integrations. Inventorying effective permissions must inspect all those paths, not just one field on a profile page.

## 2. Map the Trust Source from Input to Usage

```mermaid
flowchart LR
    U[Profile self-service] --> P[User Profile and server validation]
    A[Admin / provisioning] --> P
    E[External LDAP / IdP] --> S[Mappers and source policy]
    P --> D[User data]
    S --> D
    D --> M[Protocol mapper / privilege logic]
    M --> T[Token / assertion / entitlement]
    T --> R[API checking resource authorization]
```

For each authorization-impacting attribute, answer:

1. Which system owns its meaning and value?
2. Who can create, edit, or delete the value at that source?
3. Can the user control the value indirectly?
4. Which mappers place it into tokens or use it to grant groups/roles?
5. Which APIs trust it and what additional conditions do they check?
6. When an incorrect value has already been issued, how is it corrected and revoked?

A claim received over an HTTPS connection only proves the data came from the verified endpoint. It does not prove the user could not self-edit that claim at the external IdP. Trust sources must include write-permission governance at the upstream source.

## 3. Keycloak User Profile: Context-Based Permissions

### 3.1. Realm-Level Configuration

In **Realm settings → User profile**, manage declared attributes and their permissions. User Profile applies across contexts such as registration, profile update/review, Account Console, and administration. `view`/`edit` permissions use `user` and `admin` values to denote the corresponding contexts. See [Keycloak: Managing user attributes](https://www.keycloak.org/docs/latest/server_admin/).

`admin` in attribute configuration is not an arbitrary business role named `admin`. It designates the administrative context. Who can enter that context depends on Admin API/Console permissions and how intermediate apps use them.

Do not type role names like `teacher` or `support-agent` into `permissions.edit` thinking you have created role-based edit policies. If finer-grained authorization is needed, design around admin capabilities supported by your version or a clearly controlled business service.

### 3.2. Example Self-Service Attribute

Illustrative attribute entry in User Profile configuration:

```json
{
  "name": "preferred_display_name",
  "displayName": "Display Name",
  "multivalued": false,
  "permissions": {
    "view": ["admin", "user"],
    "edit": ["admin", "user"]
  },
  "validations": {
    "length": {
      "min": 1,
      "max": 80
    }
  }
}
```

Users may self-edit this field under this illustrative policy. Applications still must safely encode output when rendering the name; edit permission does not mean content can be injected directly into HTML or statements.

### 3.3. Example Tenant Attribute

```json
{
  "name": "tenant_id",
  "displayName": "Managing Unit",
  "multivalued": false,
  "permissions": {
    "view": ["admin", "user"],
    "edit": ["admin"]
  },
  "validations": {
    "length": {
      "min": 1,
      "max": 64
    }
  }
}
```

This is a **single attribute entry**, meant to integrate into the realm's existing configuration. Never replace the entire User Profile config with just this snippet; retain standard attributes and required policies.

Only admins may edit `tenant_id` under the policy above. That does not mean everyone allowed to call a profile backend should have the backend forward requests through the Admin API. The intermediary path must enforce self-service scope itself, as analyzed below.

Length limits validate only syntax. They do not verify that the tenant exists, that the user belongs to it, or that the current administrator is authorized to move someone to another tenant. Such business rules must be checked in the owning workflow.

### 3.4. View Permission Differs from Claim Emission

If an attribute is `admin`-viewable only on the profile, do not assume it disappears from access tokens, ID tokens, UserInfo, or SAML assertions. Profile management permissions and protocol mapper output configuration are separate layers that must be checked independently.

Conversely, a user may be allowed to view their current tenant to understand account scope while still barred from editing it. Sensitivity and authorization impact are not identical: even a public tenant ID must be protected against unauthorized editing.

## 4. Restrict Undeclared Attributes

### 4.1. Managed and Unmanaged Attributes

Managed attributes belong to the User Profile schema. Unmanaged attributes are not declared there. Keycloak offers policies such as `Disabled`, `Enabled`, `Admin can view`, and `Admin can edit`; handling permissions vary by context. Tight configuration prevents users from injecting unexpected fields. See the managed/unmanaged attributes section in [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/).

For production, prefer explicitly declaring needed fields and choosing a restrictive unmanaged policy suited to the system. Never switch to broad `Enabled` just to make a custom form stop erroring without knowing which additional attributes become open.

### 4.2. Do Not Assume Locking Unmanaged Cleans Legacy Data

A user may previously have received `access_level=admin`. Changing policy today does not guarantee historical values were purged from storage, mappers, or application copies.

Inventory existing authorization-impacting attributes, their origins, and how they are consumed. When untrusted data is found, separate locking down new writes from cleaning up old state. Never run a bulk delete without knowing which integrations depend on fields; prepare replacement and post-fix permission verification plans.

### 4.3. Fields Absent from the UI Must Still Be Protected

Hiding inputs, setting HTML `readonly`, removing a theme tab, or using display annotations does not enforce server-side authorization. Users can submit requests outside the UI.

Test application-exposed endpoints directly with test accounts: add unknown fields, modify forbidden fields, swap single values for multi-valued arrays, or omit required values. The critical criterion is **no unauthorized state mutation**, not just a UI message.

## 5. Self-Service Backends Must Not Act as Full-Privilege Admin Proxies

### 5.1. Mass Assignment Vulnerability

Suppose a portal exposes a profile-update endpoint. The backend holds a service account permitted to manage users in Keycloak. Dangerous pattern:

```text
Receive user JSON
    -> copy all fields into admin request
    -> call Admin API using service account
```

Illustrative payload a test might send:

```json
{
  "firstName": "An",
  "attributes": {
    "preferred_display_name": ["An"],
    "tenant_id": ["academy-b"],
    "access_level": ["administrator"]
  }
}
```

The user should only edit their display name, yet the backend turned a self-service input into an admin operation. An attribute like `tenant_id` marked editable by `admin` context gets updated right as configured, even though the actual caller has no permission to do so.

This is a mass-assignment and intermediary-authorization flaw. Field allowlists and scoped update objects are covered in [OWASP Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html).

### 5.2. Safer Handling Pattern

Pseudocode for a self-service path:

```text
update_my_profile(request, verified_identity):
    require authenticated identity from expected issuer
    target = resolve_current_user_from_verified_identity(verified_identity)

    allowed = {"firstName", "lastName", "preferred_display_name", "locale"}
    require request contains only fields allowed by this operation

    changes = build_explicit_update(request, allowed)
    validate_format_size_and_business_rules(changes)
    require no change to tenant, roles, groups or verified state

    execute_only_the_intended_update(target, changes)
    record_audit(actor = verified_identity, target, changed_field_names)
```

The field list above is illustrative and must align with the realm's User Profile. A field editable in an example is not automatically safe to open in every system.

Never take a target user ID from the request body and trust it as the current user. For "my profile" routes, resolve the target strictly from the verified identity. In multi-issuer/multi-realm systems, preserve issuer and subject context, avoiding identification solely by email or username which can collide or change.

If the Admin API must be used, grant the service account least privilege and restrict backend endpoints. Never give that credential to browsers. Separate self-service endpoints from admin endpoints, enforcing actor, target, and action checks server-side.

### 5.3. Partial Updates and Data Conflicts

Some update endpoints replace an entire attribute set rather than patching individual fields. A backend reading a profile, changing a name, and writing back the old set could inadvertently overwrite a tenant change just approved by an administrator.

Understand your version's API semantics: what gets replaced, what omitted fields mean, and how conflicts are handled. Never assume ETag, transactions, or version checks exist unless the API provides them.

Maintain explicit field lists, control sent payloads, and test concurrent updates in a representative environment. Audits should record the real business actor, not only the service account making the final call.

## 6. Protocol Mappers and Client Scopes Are Part of the Authorization Boundary

### 6.1. Never Populate Trusted Claims from User-Editable Fields

Protocol mappers can emit attributes or role mappings into tokens/assertions; see [Keycloak: Protocol Mappers](https://www.keycloak.org/admin-api/protocol-mappers). Consequently, review mappers alongside write permissions on data sources rather than treating them separately.

| Data path | Risk | Design direction |
|---|---|---|
| `preferred_display_name` → display claim | User-controlled content | Use for display only with safe output handling |
| Self-editable attribute → `is_admin` | Self-privilege escalation in app | Remove privilege mapping from that source; use managed roles |
| Onboarding-provisioned `tenant_id` → tenant claim | Depends on entire write and tenant-transfer workflow | Lock self-editing; enforce tenant/authorization at API |
| Managed groups/roles → role claims | Accidental or excessive grants via groups/composites | Inventory memberships, granting rights, and client scopes |
| Private attribute → token sent to many clients | Data leakage | Emit only data needed for the exact purpose |

Avoid claim-name collisions or conflicts with security claims trusted by applications. Govern the exact paths producing `iss`, `sub`, `aud`, roles, and authorization claims; never use a "map all attributes" mapper as a shortcut for extending profiles.

### 6.2. Scopes Do Not Validate Data Provenance

A client requesting the `profile` scope or a custom scope does not make the data inside trustworthy for authorization. Scopes govern which data/permissions are requested per protocol and configuration; they do not prove who had permission to modify the claim's source.

If every client is granted a scope containing sensitive attributes, data meant only for backoffice can leak to student apps. Separate data-receipt needs from authorization needs and inspect both.

### 6.3. Protect Who Can Edit Mappers

Someone without direct admin roles can still cause broad impact if allowed to edit mappers, client scopes, groups, or sync logic. For instance, a mapper hardcoding a privileged claim can trick APIs into granting permissions.

Therefore, permissions to edit clients/mappers and permissions to manage roles must be evaluated together. Admin delegation capabilities vary across Keycloak versions; never assume a permission named "manage client" edits only harmless fields. Test the exact granted privilege scope using a representative account.

## 7. LDAP, IdP, and Provisioning: External Data Is Not Automatically Authoritative

### 7.1. Read-Only LDAP in Keycloak Is Not Enough

Suppose Keycloak disallows editing `department` and the LDAP mapper is read-only. If employees can still self-edit `department` in a corporate directory portal, that data remains user-controlled input.

Know the ACLs in the directory and upstream source systems. A low-privilege Keycloak bind account protects the directory, yet does not prove values it reads originate from a trusted administrative source.

For authorization-impacting fields, pick source attributes with clear ownership, restrict writers, and define conflict resolution between local and federated values. Re-test after syncs and logins, not only immediately after admin edits.

### 7.2. Claims from External IdPs

An IdP can sign `organization=academy-a`, yet the user might have typed `organization` themselves on that side. A signature proves who issued the data, not the business authority you intend to assign it.

When mapping data from IdPs:

- Classify which fields are display-only versus eligible to drive authorization.
- Verify who has write authority at the source IdP.
- Control how data is imported initially and updated on subsequent logins.
- Check whether Review Profile lets users edit values before saving.
- Never grant tenants/groups/roles solely based on a signed self-declared field.

A verified email proves mailbox control under the flow's conditions. It does not prove an instructor contract, employment status, or tenant admin rights. Those relationships need dedicated provisioning workflows.

### 7.3. Imports and Service Accounts

A CSV file or provisioning job can inject privileged values into many profiles at once. Control file origins, approver rights, schemas, permitted tenant/role lists, and batch auditing.

Never use one full-privilege service account for syncing display names, granting roles, and migrating tenants. If a job only updates non-authorization data, do not grant it access to alter realm config or authorization attributes.

If extensions or custom APIs write directly to the user model, verify whether they enforce the intended schema and permissions. Never assume all extension code passes through the same User Profile checks.

## 8. Designing Onboarding and Multi-Tenant Administration

### 8.1. Users Submit Requests; the Server Decides Privileges

You may let users enter an invite code or pick an organization during signup, but treat that as a **join request**, not a trusted tenant value.

Example:

```text
User submits invite code
    -> server verifies issuer, expiration, and usage conditions
    -> determines tenant and maximum permitted role from the invite
    -> writes membership/tenant via trusted operation
    -> marks invite used per policy
```

Never accept both `tenant_id` and `role=tenant-admin` from a form and persist them after only a non-empty check. If an invite permits only student access, users must not escalate to admin by adding one extra field.

### 8.2. Tenant Admins Cannot Change Their Own Boundary

A tenant admin may be authorized to manage students in tenant A. Prevent them from:

- Moving themselves into tenant B.
- Editing a target's tenant to pull out-of-scope data into their own scope.
- Granting themselves realm admin or roles exceeding delegated rights.
- Adding users to groups carrying cross-tenant privileges.
- Editing mappers or attribute sources to forge privileged claims indirectly.

User Profile `edit=["admin"]` cannot express "admin A may edit only users in A and cannot change tenants." You need appropriate admin/business-layer policies checking both current target state and post-change state.

### 8.3. APIs Must Still Protect Resources

Even when `tenant_id` is tightly guarded, APIs must authorize resource access. Never treat `tenant_id` in a URL or body as access permission just because the token holds a valid tenant.

Pseudocode example:

```text
require token is valid for this API
actor = resolve_authorized_principal(token)
resource = load_requested_resource()

require actor may perform this action
require actor's allowed tenant scope includes resource.tenant_id
require any additional business conditions
```

Default-deny and per-action/per-object authorization checks follow [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Never assume everyone belongs to a single tenant if the product actually supports multiple memberships. Data models and tokens must represent that model accurately instead of using a mutable string to switch privileges.

## 9. Testing from Input to Effective Permissions

### 9.1. Test Accounts and State

Prepare at minimum:

- Regular user in tenant A.
- Regular user in tenant B.
- Admin scoped to tenant A.
- Provisioning account and support account with only required permissions.
- Users coming through LDAP/IdP if those integrations are enabled.

Use test data and snapshot baseline state for comparison. Avoid placing real tokens, passwords, or unnecessary personal data into reports.

### 9.2. Verification Matrix

| Case | Expected outcome |
|---|---|
| User edits valid display name | Saved properly, no other fields altered |
| User adds `tenant_id`, `is_admin`, or out-of-allowlist field | Produces no unauthorized changes |
| User submits forbidden field despite absent UI input | Server still enforces policy |
| Single value swapped for multi-valued array | Does not corrupt tenant/privilege meaning; invalid values handled properly |
| Authorization-impacting field deleted | Does not fall back to broad-privilege defaults |
| Edits via Account Console and in-flow profile update | Same intended permission boundary |
| Signup or Review Profile from broker | Cannot self-declare privileged tenant/role |
| Self-service backend using Admin API | Writes only allowlist, targeting verified user |
| Tenant A admin edits tenant B user | Rejected per scope policy |
| Tenant A admin changes own tenant | Blocked if outside authority |
| User with limited client/mapper edit rights | Cannot craft out-of-scope privileged claims |
| LDAP/IdP sync after admin edit | Source-precedence and permission behavior stays right |
| Profile data edited then fresh token obtained | Claims and roles still reflect approved sources |
| Token used to call API for another tenant's resource | API rejects per scope |

Do not require every version and endpoint to return the same HTTP status for forbidden fields. Some paths may reject the request while others ignore disallowed fields. The security criterion is zero unauthorized writes, zero unintended privileges, and no unintended loss of valid data.

### 9.3. Check Both Old and New Tokens

Already-issued tokens do not mutate when attributes or roles change. Obtain fresh tokens via the proper flow to inspect what current mappers emit, while also assessing how long old tokens remain accepted by APIs.

If the goal is emergency privilege revocation, locking a field in User Profile alone is insufficient. Remediate stored values, derived roles/groups, issued tokens/sessions, and application permission caches per design.

## 10. Responding When Users Have Self-Assigned Privileges

### 10.1. Block Unsafe Write and Consumption Paths

First identify the entry path: Keycloak self-service, intermediary backend, unmanaged attributes, IdP, LDAP, or import job. Lock down unauthorized modification paths and stop trusting compromised claims for authorization.

Do not patch only the UI. Do not change only the mapper while leaving indirectly granted roles/groups intact. Trace the data everywhere it produced effective rights.

### 10.2. Verifiable Cleanup and Revocation

A remediation plan may include:

1. Inventory affected accounts and values using controlled read-only queries/workflows.
2. Reconcile against trusted business sources to restore true tenants, states, and privileges.
3. Remove wrongly granted roles/groups or entitlements through approved workflows.
4. Evaluate session termination, token revocation, or API-side blocking where needed.
5. Verify fresh tokens and business actions post-remediation.
6. Review audits to check for unauthorized resource access or tampering.

Missing or invalid values must fail safely. Never coerce every malformed value into a broad-privilege default tenant or admin role "so users can keep working."

### 10.3. Audit and Detect Sensitive Changes

Monitor changes to fields such as tenant, staff status, special privileges, and membership sources, along with actor and execution path. For operations routed through service accounts, preserve the business actor and correlation ID at the application layer.

Do not dump entire profiles into logs on every name change. Log field names, targets, sources, and details needed for investigation per data policy. Audit read permissions must also be restricted because history can hold sensitive records.

## 11. Case Study

A learning platform uses the `teacher_verified` attribute to permit publishing courses. Users do not see this field in the Account Console. However:

- The realm allows unmanaged attributes across all contexts.
- The portal forwards the entire profile-update JSON to the Admin API via a service account.
- A mapper puts `teacher_verified` into access tokens.
- The API grants publishing rights if the claim holds the string `true`.
- An external IdP also has a user-editable field with a similar name.

**Task:** Explain why hiding the field is insufficient and propose a remediation sequence.

**Analysis approach:**

1. Multiple user-controllable paths affect the value despite UI hiding. Backend mass assignment can even turn self-service actions into admin updates.
2. Explicitly declare `teacher_verified` writable only by trusted sources and tighten unmanaged attribute policy. Protect the portal write path with a dedicated allowlist.
3. Designate the authoritative service or admin role for verifying instructors; self-entered IdP fields must not automatically flip that status.
4. Review mappers and APIs. Use strict data representations/checks so arbitrary strings or missing values never grant access. Renaming the claim does not fix the data source.
5. Hunt for self-assigned values, derived permissions, and still-valid tokens. Clean up, revoke as needed, and re-test publishing rights.
6. Test signup, Account Console, backend, Review Profile, IdP sync, and fresh tokens.

Decision template for an authorization-impacting attribute:

```text
Attribute and business meaning:
Who owns the data source:
Who may view / who may edit:
User Profile context:
Accepted IdP/LDAP/provisioning sources:
Which backends/APIs may update it:
Mappers and client scopes emitting it:
Roles/groups/entitlements it can trigger:
APIs/resources using it for authorization:
Handling of missing, multi-valued, or malformed values:
Legacy data cleanup and effect revocation plan:
Test evidence for self-edit and cross-tenant checks:
```

The ultimate goal is ensuring users modify only data within their authority, while access privileges derive from trusted sources and workflows. Any field stored by Keycloak or signed into a token must still be evaluated by **who could create and modify that value**.