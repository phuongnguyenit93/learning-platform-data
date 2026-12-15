# Preventing users from self-editing authorization attributes

A Keycloak-signed claim is trustworthy for authorization only when its source data and write paths are properly controlled. If a user can modify their own `tenant_id`, `approval_level`, or `is_admin` attribute while a mapper emits that attribute into tokens trusted by an API, the user can escalate privileges without forging any signature.

The flaw lies at the boundary between **user self-declared data** and **data provisioned by an authoritative system**. Protocol mappers transfer data into tokens; they do not verify whether the user had authority to hold that value.

This lesson belongs to the **Scopes and mappers** chapter, focusing on protecting attribute sources, write permissions in Keycloak, and intermediate APIs. The content applies to centralized identity systems, OIDC/SAML, and diverse application platforms, independent of programming language or security framework.

## 1. A privilege-escalation path without tampering with tokens

Suppose a system has:

```text
User attribute: tenant_id
Mapper: tenant_id → app_context.tenant_id in access token
API: uses app_context.tenant_id to select organization data
```

User An belongs to organization A. If the Account Console or a profile API allows An to edit `tenant_id` to B, the next token issuance can emit claim B exactly as the mapper is configured.

```mermaid
flowchart LR
    U[User edits attribute] --> P[Profile stores another org's tenant_id]
    P --> M[Mapper reads value]
    M --> T[Keycloak signs token]
    T --> A[API trusts claim to select data]
    A --> E[Unauthorized access if source and membership checks are missing]
```

The token can be completely valid in signature, issuer, and expiration. Yet the API makes the wrong decision if it trusts a value the subject could grant themselves.

Therefore, token verification and protecting claim sources are complementary requirements.

## 2. Classifying attributes by trust level

Not every profile field needs identical locking.

| Data category | Examples | Reference write policy |
|---|---|---|
| UX preferences | Language, display name | User may edit within appropriate bounds |
| Verified info | Recovery email, verification status | Via verification workflow and authoritative source |
| Organizational links | Employee ID, org code, membership | HR system, org governance, or trusted provisioning |
| Authorization-affecting data | Approval level, operational scope, admin flags | Controlled permission-granting workflow |
| Request-only data | Requested org to join, requested role | May be submitted by user, never treated as granted permission |

Field names do not determine protection levels. A field named `department` that seems purely cosmetic becomes sensitive the moment an API uses it to grant access to payroll data.

Inventory **how data is consumed**, not just its label.

## 3. Identifying authoritative sources

Every authorization-affecting attribute should have a clearly defined write source:

```text
employee_id → HR system
organization_id → organization management system
approval_level → permission approval workflow
preferred_language → user
```

For each field, answer:

1. Who creates the initial value?
2. Who can change it and through which workflow?
3. Is Keycloak the system of record or a replica from another system?
4. When does synchronization happen?
5. If conflicts occur, which source wins?
6. Which claims and applications consume this value?
7. What happens if the value is missing or invalid?

Do not allow user self-edits, admin edits, and IdP overwrites to simultaneously mutate the same authorization attribute without explicit rules.

## 4. Protecting with User Profile permissions

### 4.1. View permission differs from edit permission

In User Profile configuration, attributes can specify view and edit permissions by context. A field can be visible to users for reference while editable only in administrative contexts.

Illustrative excerpt of an attribute definition:

```json
{
  "name": "department_code",
  "displayName": "Department code",
  "permissions": {
    "view": ["admin", "user"],
    "edit": ["admin"]
  },
  "validations": {
    "pattern": {
      "pattern": "^[A-Z][A-Z0-9_]{1,31}$"
    }
  },
  "multivalued": false
}
```

This snippet illustrates a single attribute definition, not a complete User Profile configuration to overwrite a realm with. Field names and structures must match your running version.

With this setting, users can see their department code yet cannot edit it via user flows obeying profile policy.

### 4.2. admin and user are contexts, not arbitrary role names

In User Profile permissions, values like `admin` and `user` represent attribute-management contexts in Keycloak's mechanism. They do not mean creating a role named `admin` gives a user write access to that field.

Permissions of Admin API callers or administrators must still be controlled separately. If an intermediate API uses a broad management token to write data on behalf of users, restricting a field to the admin context does not stop that intermediate API from forwarding unauthorized updates.

### 4.3. Validators do not replace write permissions

The regex above constrains syntax, yet both `CONTENT` and `FINANCE` can pass syntax checks. A user in Content must still not switch themselves to Finance merely because the string matches the pattern.

You need all of:

```text
Proper write permissions
+ authoritative source
+ valid data format
+ value matching business relationships
```

### 4.4. Do not protect by hiding fields

The following are insufficient:

- Hiding an input with CSS.
- Not rendering the field in the frontend.
- Setting an input to disabled while the server still accepts the field.
- Blocking the save button in JavaScript.

Users can send direct HTTP requests. The server must reject or refuse unauthorized updates per contract, leaving stored state unchanged.

## 5. Controlling unmanaged attributes

A realm may have a policy governing attributes not declared in User Profile, depending on version and configuration. Do not assume arbitrary attribute names should be accepted from users.

If unmanaged attributes are allowed, evaluate:

- Can a user create an attribute whose name matches a source read by a mapper?
- Does an intermediate API accept arbitrary keys inside `attributes`?
- Could a future mapper change accidentally begin trusting a field previously created by a user?
- Are there aliases, case differences, or multiple mapping paths with the same meaning?

Prefer explicitly managing permitted attributes rather than merely blocklisting a few sensitive names. Unmanaged-attribute policies should fit actual needs, not be opened wide to fix a minor input error.

Do not rely on a mapper not existing today to keep a user-writable attribute harmless forever. Before using an existing field for authorization, audit its history and provenance.

## 6. Inventorying every write path

A field that is read-only in the Account Console can still be altered via another API if that API runs with higher privileges.

| Write path | What to inspect |
|---|---|
| Account Console | User Profile permissions enforced server-side |
| Self-registration form | Authorization attributes not accepted as approved data |
| Update-profile required action | Does not open write access to sensitive fields beyond policy |
| Application profile API | Field allowlist and exact subject verification |
| Admin API via backend | Never forward arbitrary payloads using a management token |
| LDAP/federation sync | Right source, write capability, and sync rules |
| IdP broker login | Inbound claims come from trusted sources and map properly |
| Imports or provisioning jobs | Schema, actor permissions, and source data verified |
| Custom extensions | Do not bypass policies or write directly outside designed boundaries |

The goal is ensuring no overlooked path turns self-declared data into administrative data.

## 7. Preventing mass assignment in intermediate APIs

### 7.1. Dangerous pattern

Suppose an application exposes a profile update endpoint. The backend accepts an object from the browser and forwards all of it to the Admin API using a management token.

User-submitted payload:

```json
{
  "display_name": "An",
  "preferred_language": "vi",
  "tenant_id": "company-b",
  "approval_level": "senior"
}
```

If the backend blindly maps every field into the profile, it uses its own administrative privileges to perform changes the user could never make directly.

This is an input-authorization flaw; hiding fields in the Account Console does not fix it.

### 7.2. Use per-operation allowlists

Example logic for a self-service API:

```text
allowedFields = {display_name, preferred_language}

principal = authenticatedPrincipal()
userId = resolveAccountFromTrustedIdentity(principal)

reject fields outside allowedFields
validate each allowed field
update only the approved fields for userId
record outcome without sensitive values
```

The target account is resolved from the authenticated session/identity, never copied directly from a user-supplied `user_id` field.

If an endpoint lets administrators edit sensitive attributes, it must be a distinct administrative operation with corresponding roles, object checks, and auditing. Do not share one generic endpoint and hope the frontend sends only appropriate fields.

### 7.3. Do not rely on short blocklists

Stripping only `is_admin` from payloads can miss `tenant_id`, `approvalLevel`, or a new key added to a mapper later. Allowlists explicitly state what the operation is authorized to modify and resist accidental schema expansion.

Also handle nested structures, multivalued fields, and supported aliases. Checking only top-level keys will not protect arbitrary keys nested inside an `attributes` object.

## 8. Inbound IdP and federation mappings are also data-provisioning paths

### 8.1. An IdP signature does not prove every value was admin-provisioned

A trusted IdP can sign a claim taken from a profile field that its own users can edit. If Keycloak maps that claim into `tenant_id` and an API treats it as an assigned organization membership, trust boundaries remain broken.

Understand the provenance of each IdP claim rather than merely verifying the inbound token issuer.

### 8.2. Synchronization can restore old or wrong values

If `department_code` is edited locally while LDAP holds another value, the next sync may overwrite it per configuration. If the external source is authoritative, changes must occur there.

Conversely, if the external source is not authorized to determine an authorization attribute, mappers from that source must never overwrite trusted administrative values.

### 8.3. Test both first login and subsequent logins

A mapping may run only on account creation or continue updating on later logins/syncs depending on mode. Test both phases so accounts that start right are not later overwritten from a less trusted source.

## 9. Do not replace roles with arbitrary profile flags

When a permission is effectively a role, using roles/groups and proper provisioning workflows is usually far more auditable than a custom attribute.

Example requiring caution:

```text
User attribute is_admin = true
Mapper emits app_context.is_admin
API permits all operations if claim is truthy
```

Risks include write permissions on the source, string coercion, and missing-value handling. The string `"false"` can still evaluate as true if an application uses loose truthy checks.

Not every policy must become a role. Attributes can be valid inputs for contextual authorization, provided they have authoritative sources, clear schemas, and type/value checks at enforcement points.

Roles must also be protected: users must not be able to join privileged groups or use broad admin APIs to assign roles to themselves. Locking attributes addresses only part of the escalation surface.

## 10. Allowing tenant switching differs from allowing self-granted membership

A user may legitimately belong to multiple organizations and need to pick an active workspace. Do not solve this by banning all tenant selection, nor by letting users write organization memberships freely.

Appropriate model:

```text
1. User submits desired tenant.
2. Server verifies membership against an authoritative source.
3. Only if permitted, the system establishes tenant context per design.
4. API continues matching resource tenant and subject permissions.
```

The user-selected value is a **context-switch request**. It does not create new membership.

If a token carries an active tenant, ensure the value is generated after verification and bound to the right session/client. Never echo a browser parameter straight into a claim as an approved membership.

## 11. Reviewing mappers and all claim emission targets

When an attribute affects permissions, check:

- Which mappers read that attribute?
- Do mappers sit on a client or a shared client scope?
- Does the claim emit into access tokens, ID tokens, UserInfo, or SAML assertions?
- Do other mappers read aliases or copies of the same info?
- Do hardcoded/custom mappers generate permissions via another path?
- Which clients and APIs trust this claim?

Fixing write permissions may not clean up data already copied into applications or session notes earlier. Understand the full data path.

Do not assume role scope mappings stop an attribute mapper from emitting a claim named like a role. Role mappers and user attribute mappers follow separate sources and rules.

## 12. Old tokens and already altered data

Locking write permissions only prevents future changes through the protected path. It does not automatically fix corrupted stored values or rewrite already issued JWTs.

For example:

```text
09:00  User writes unauthorized tenant_id
09:01  Token containing that tenant_id is issued
09:05  Admin locks attribute edit permissions
09:06  Old token still carries the emitted claim
```

When remediating an exploited bug or potentially corrupted data:

1. Block the invalid write path.
2. Identify accounts and values requiring reconciliation.
3. Restore data from authoritative sources rather than guessing from current values.
4. Handle sessions, refresh tokens, old access tokens, and caches per revocation requirements.
5. Assess impact on business data and profile copies.

APIs verifying JWTs only locally may keep trusting old claims until tokens expire or supplemental revocation takes effect. Remediation plans must cover this window.

## 13. Testing with direct requests

Do not merely open the Account Console and see that a field lacks an edit button. Use a test account and send direct requests against every self-service path the system exposes.

For each path, verify:

```text
Unprivileged user attempts to alter sensitive field
→ server refuses the change
→ reading back the source confirms the value is unchanged
→ fresh token does not carry the unauthorized value
```

Seeing an error response alone is insufficient if the value was still persisted before the error occurred. Conversely, a system might ignore disallowed fields instead of throwing an error; the core criterion is that no unauthorized change persists and behavior matches the contract.

### Reference test matrix

| Scenario | Result to confirm |
|---|---|
| User edits allowed language | Permitted per policy |
| User edits `department_code` | Unchanged when only admin context may write |
| User injects `tenant_id` into profile API | Not forwarded into an administrative update |
| Nested payload inside `attributes` with sensitive key | Still properly controlled |
| Registration form includes unauthorized permission field | Does not create privileged value |
| Update-profile required action | Does not open write access beyond User Profile policy |
| Broker returns claim from upstream user-editable field | Not treated as authoritative outside policy |
| LDAP sync reruns | Values follow authoritative source and configured mode |
| User selects tenant without membership | Context switch denied |
| Authorized admin updates valid value | Succeeds with administrative audit trail |
| Admin enters invalid format | Validator or business layer handles per contract |
| Token issued after valid source update | Claim reflects right type and value |
| Old token containing pre-remediation claim | Access behavior matches revocation plan |
| API receives token with role yet wrong resource tenant | Data boundary enforced |

## 14. Observability and auditing changes

Capture sufficient metadata to trace sensitive updates:

- Acting subject or system.
- Target user and realm/tenant scope.
- Affected attribute name.
- Request source and approval reference if any.
- Outcome, timestamp, and correlation ID.

Configure events and logs per version capabilities. Do not assume all changes across every provider share identical built-in history.

Do not log passwords, tokens, credential secrets, or entire profiles for troubleshooting convenience. For sensitive attribute values, decide logging policy based on purpose and log access controls.

Repeated errors from a normal user may reflect invalid usage or an application sending buggy payloads. Investigate from evidence before assuming intent, while still blocking unauthorized edits.

## 15. Rollout workflow for protecting attributes

When a currently self-editable field is about to be used for authorization, do not merely add a mapper and lock the UI.

Reference workflow:

1. Define the new permission semantics and authoritative source.
2. Inventory every write path and every reader of the attribute.
3. Reconcile existing data to purge untrusted self-declared values.
4. Configure User Profile permissions, validators, and unmanaged-attribute policies.
5. Harden intermediate APIs with allowlists and target-subject checks.
6. Inspect IdP/federation mappings and import jobs.
7. Configure mappers with an explicit claim contract.
8. Test write permissions, fresh tokens, and resource authorization.
9. Handle old tokens/caches if the transition shifts trust levels or permissions.
10. Monitor post-deployment and assign long-term data ownership.

If multiple clients share a scope, evaluate blast radius before emitting a new authorization-bearing claim.

## 16. Lab exercise

In a test realm, create:

```text
preferred_language: user-editable
department_code: user-viewable, editable only in admin context
tenant_id: sourced from administrative provisioning or trusted membership
```

Add mappers to inspect claims in tokens, then perform:

1. Change language through self-service and confirm success.
2. Attempt to edit `department_code` via UI and direct requests.
3. Read back the profile and issue a fresh token to verify no unauthorized change occurred.
4. Attempt to submit `tenant_id` through an illustrative profile API using an allowlist.
5. Use an authorized admin operation to update a valid `department_code`.
6. Verify the new token has the updated value while old tokens keep the prior snapshot.
7. Attempt to access another tenant's resource even with an organization claim present.

The expected outcome is proving users can modify only data they are authorized to control, while authorization-bearing attributes flow from authoritative sources through mappers to tested enforcement points. Protecting token signatures delivers full value only when the data the server signs is protected too.