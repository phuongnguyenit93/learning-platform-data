# Mapping roles, groups, and user attributes

Protocol mappers are the bridge between Keycloak's internal data model and the data contract an application receives. A user having roles, belonging to groups, or holding profile attributes does not mean all of that information automatically appears in every token.

Proper mapping answers four questions: where data comes from, who has permission to change it, which claim represents it, and what decisions the application is allowed to make from that claim.

## 1. Lesson objectives

After this lesson, you will be able to:

- Distinguish output mappers from role assignment, group membership changes, and inbound data synchronization.
- Select appropriate mappers for realm roles, client roles, group memberships, and user attributes.
- Design consistent claim names, data types, and multiplicity.
- Control write sources for attributes that affect authorization.
- Verify mappers across client scopes, token types, and user or service account contexts.
- Identify risks from colliding claim names, self-declared tenant data, and tokens issued before permissions changed.

Examples focus on OIDC and JWTs in Keycloak, independent of application language or framework. For SAML, data is mapped into attributes and assertion elements via corresponding mappers; do not apply the JSON structures in this lesson directly to SAML.

## 2. Distinguishing source data from output data

A data flow can consist of:

```text
Authoritative source
  -> users, roles, groups, and attributes in Keycloak
  -> client scopes and applicability conditions
  -> protocol mapper
  -> claim in token or selected output
  -> application verification and interpretation
```

Operations occur at distinct layers:

| Operation | Example | Primary impact |
|---|---|---|
| Granting permissions | Assigning `orders-api:order-reader` | Changes subject's effective roles |
| Managing membership | Adding to `/departments/finance` | Changes group relationships and associated permissions |
| Managing profile | Updating `employeeId` | Changes user data |
| Inbound synchronization | Mapper from external IdP or federation source | Brings data into the identity model per configuration |
| Output mapping | User Attribute Mapper creating `employee_id` | Represents data in protocol outputs |

The output protocol mappers covered in this lesson do not replace assigning roles or adding groups. Putting a string into a claim named `roles` does not turn that string into a properly managed Keycloak role.

Also distinguish protocol mappers from identity provider mappers. One serves data sent from Keycloak to clients; the other can participate in ingesting or linking data from an external identity provider into Keycloak.

## 3. Claim contracts must be defined upfront

Suppose an API needs to receive:

```text
Identity: issuer and subject per OIDC contract
Order reading permission: client role of orders-api
Groups for UX: accepted group paths
Employee ID: string that may have leading zeros
Tenant membership: only from an authoritative management source, if truly needed in token
```

An illustrative contract table:

| Claim | Source | Type | What does the application use it for? |
|---|---|---|---|
| `resource_access.orders-api.roles` | Effective client roles within allowed scope | String array | Action authorization checks |
| `groups` | Memberships selected by mapper | Array of path strings | Display or agreed policies |
| `employee_id` | Write-protected `employeeId` attribute | String | Business reference per linking rules |
| `tenant_ids` | Membership managed by authoritative system | String array | One input to tenant scope checks |

A claim name does not determine trustworthiness. A `tenant_ids` claim drawn from a user-editable attribute is not equivalent to a claim with the same name drawn from a governed membership system.

Prefer not overwriting protocol claims such as `iss`, `sub`, `aud`, `exp` with arbitrary profile attributes. If audience or identification behavior needs adjustment, use dedicated configuration and review it as a security contract change.

## 4. Mapping realm roles

Realm roles are defined at the realm level. With standard role mappers, a common structure is:

```json
{
  "realm_access": {
    "roles": ["employee", "finance-reviewer"]
  }
}
```

These roles must be effective for the subject, and their appearance in tokens depends on role scope and associated mapper configuration.

Role sources can include:

- Direct assignment.
- Roles received through groups.
- Member roles of composites.
- Configured mapping or synchronization from an identity source.

Do not conclude a role does not exist merely because it is not directly assigned. Equally, do not conclude a role definitely appears in every token merely because it is effective in Keycloak.

### Keep realm-level role semantics clear

A realm role `employee` can be a classification used across many applications. It does not automatically mean the user can read all internal data.

If an API interprets `employee` as access permission, that policy must be explicitly defined. Mappers only transport information; they do not make the full business decision.

## 5. Mapping client roles and preserving namespaces

Client roles belong to a specific client within the realm. Common claim structure:

```json
{
  "resource_access": {
    "orders-api": {
      "roles": ["order-reader"]
    },
    "billing-api": {
      "roles": ["invoice-reader"]
    }
  }
}
```

In this example, permissions for `orders-api` and `billing-api` sit in two separate namespaces. The orders API must not treat a role under `billing-api` as its own permission merely because the role name looks similar.

### Two identically named roles can still differ

```json
{
  "resource_access": {
    "orders-api": { "roles": ["reader"] },
    "billing-api": { "roles": ["reader"] }
  }
}
```

If a custom mapper flattens them into:

```json
{
  "roles": ["reader"]
}
```

the information about which client owns the role is lost. To use a flat structure, establish clear namespacing rules—such as unambiguous names agreed upon with applications—rather than merging and leaving each API to guess.

### Mappers, role scope, and audience are separate layers

For a client role to appear and be properly consumed by an API, check:

1. The subject holds the effective role.
2. The role is within the permitted scope of the client context when scope limits apply.
3. The mapper creates the claim in the right output type.
4. The token has an audience matching the API.
5. The API reads the right namespace and checks resource conditions.

Having a role in the payload does not replace audience verification. A valid signature also does not mean a token is intended for every API.

## 6. Mapping group membership

A Group Membership Mapper can represent a user's groups in a claim, typically as an array of strings.

For example:

```json
{
  "groups": [
    "/departments/finance/reviewers",
    "/projects/inventory"
  ]
}
```

A key choice is whether to emit the full path or only the group name.

### Why full paths are useful

Suppose you have:

```text
/departments/finance/reviewers
/departments/legal/reviewers
```

If only short names are emitted:

```json
{
  "groups": ["reviewers"]
}
```

the application cannot distinguish finance reviewers from legal reviewers. Full paths preserve organizational context, though they also expose group structure that applications might not need to know.

### Paths are not immutable identifiers

Renaming a group or moving it under a different parent changes the emitted path. If an application checks path strings, reorganizing groups becomes a contract change for applications.

Do not assume a path containing a parent group means the claim also includes a separate array element for that parent group. Verify the exact list emitted by the mapper and how the application interprets it.

### A group claim does not equate to all inherited permissions

Users can receive roles from groups and composites. Group mappers emit memberships per configuration; role mappers emit roles through a separate mechanism.

An API needing `invoice-approver` permission should normally check that permission contract directly, rather than inferring it from a department name unless that is an explicitly chosen policy.

## 7. Example Group Membership Mapper configuration

An illustrative protocol mapper in Keycloak configuration representation:

```json
{
  "name": "application-groups",
  "protocol": "openid-connect",
  "protocolMapper": "oidc-group-membership-mapper",
  "config": {
    "claim.name": "groups",
    "full.path": "true",
    "access.token.claim": "true",
    "id.token.claim": "false",
    "userinfo.token.claim": "false"
  }
}
```

This is a mapper snippet, not a complete client or client scope. Verify schema and options supported by your running version before applying via administrative tools.

In this example, data is requested for the access token, not for ID token or UserInfo via those flags. If the application only needs groups for UI display, consider which output is genuinely needed rather than emitting everywhere.

### Full Scope Allowed is not a group filter

Disabling Full Scope Allowed does not automatically remove unrelated groups from a group mapper. It is a role-limiting mechanism, not a general filter for every claim.

If only a subset of memberships should be emitted, use supported mapper designs or data sources and test appropriately. Do not assume a group mapper only includes groups whose roles fall inside the role scope.

## 8. Mapping user attributes

Custom attributes are typically managed as single or multiple values. An illustrative representation:

```json
{
  "attributes": {
    "employeeId": ["000042"],
    "costCenter": ["FIN-02"],
    "tenantIds": ["tenant-a", "tenant-b"]
  }
}
```

The application may expect claims:

```json
{
  "employee_id": "000042",
  "cost_center": "FIN-02",
  "tenant_ids": ["tenant-a", "tenant-b"]
}
```

Decisions needed:

| Setting | Question |
|---|---|
| Source attribute | Does the mapper read the exact name and data type in Keycloak? |
| Claim name | What claim name does the app expect? Does it collide with another claim? |
| JSON type | String, number, boolean, or another structure? |
| Multivalued | Even with one value, does the application require an array? |
| Output | Access token, ID token, or UserInfo? |
| Applicable scope | Is data issued by default or on request? |
| Write permissions | Who can alter the source data? |

### User Properties and User Attributes are not the same source

Fields like username, email, or certain basic user-model fields have specialized mappers or property mechanisms. Custom attributes like `employeeId` are usually read with a User Attribute Mapper.

Do not assume a key in the attributes map carries the same meaning as a built-in user field. Choose the right source to avoid emitting incorrect emails or verification states.

## 9. Example User Attribute Mapper

```json
{
  "name": "employee-id",
  "protocol": "openid-connect",
  "protocolMapper": "oidc-usermodel-attribute-mapper",
  "config": {
    "user.attribute": "employeeId",
    "claim.name": "employee_id",
    "jsonType.label": "String",
    "multivalued": "false",
    "access.token.claim": "true",
    "id.token.claim": "false",
    "userinfo.token.claim": "false"
  }
}
```

This illustrative mapper preserves an employee ID as a string. Choosing string retains leading zeros and avoids treating a business identifier as an arithmetic quantity.

Do not infer from this config snippet that `employeeId` is authoritative by itself. Creation sources and edit permissions still require separate design.

### Multivalued attributes

For `tenantIds`, if the contract requires an array, enable the appropriate multivalued setting and test outcomes for:

- Zero values.
- One value.
- Multiple values.
- Duplicate or invalid values in the source.

Do not let the same claim be a string sometimes and an array other times merely because the element count changes. Applications should validate schemas and reject out-of-contract data in sensitive decisions.

### Booleans and numbers must be verified

The string `"false"` differs from the JSON boolean `false`. An application that only checks claim presence or coerces non-empty strings to true may grant permissions unintentionally.

Similarly, an identifier like `000042` should not become the number `42` if business semantics require preserving its representation. Do not use type conversion as a substitute for validating source data.

## 10. Attribute write permissions matter more than claim names

Suppose mappers produce:

```json
{
  "tenant_ids": ["tenant-a"],
  "is_tenant_admin": true
}
```

If users can edit `tenantIds` and `isTenantAdmin` themselves in their profile, they can directly influence claims trusted by the API.

A signed token only proves the content was issued by Keycloak through a trusted mechanism. It does not automatically prove every source value was verified by an authoritative party.

### Classifying write sources

| Data | Potentially appropriate write source |
|---|---|
| Display name, UI language | User within validation limits |
| Employee ID, verified unit | HR system or authorized provisioning service |
| Tenant membership | Tenant management system or verified invitation workflow |
| Administrative privileges | Protected and approved authorization mechanism |
| Self-declared info | Stored separately and not used directly as privilege evidence |

User Profile configuration must reflect appropriate view, edit, and validation rules. Also inspect Admin REST paths, federation, and brokers that can write data—not just user self-service forms.

### External sources also require per-field authorization

A partner IdP trusted to authenticate users is not necessarily trusted to assert that a user is an internal tenant administrator.

Inbound mappers must have distinct rules per data category. Do not pass an attribute from a partner straight into a permission claim merely because both share the name `role`.

## 11. Avoiding colliding claim names and ambiguous structures

Two mappers writing to the same claim can produce behavior dependent on configuration or mapper execution, leaving the application without a clear contract.

For example:

```text
Mapper A:
  realm roles -> roles claim

Mapper B:
  self-declared attribute roles -> roles claim
```

A claim that sometimes holds managed roles and sometimes holds profile data is an unacceptable design.

### Practical rules

- Every claim has one clear source and owner.
- Do not use one name for both descriptive data and authorization data.
- Do not rely on mapper order to determine which value wins.
- For nested claims, standardize schemas instead of letting mappers create potentially conflicting structures.
- Do not overwrite protocol claims with arbitrary data.

If a schema change is needed, treat it as a contract change with token-consuming applications. Do not silently change `groups` from an array to a comma-separated string.

## 12. Mapper placement and applicability scope

Mappers can be managed via shared client scopes or client-specific configuration per the version's mechanisms.

```text
Shared client scope
  -> employee_id mapper
  -> linked to application A
  -> linked to application B
```

Editing a shared mapper can alter data for both A and B. Find all linked clients before making edits.

### Default and optional

- Default client scopes can apply without the client explicitly sending the scope name in the request.
- Optional client scopes usually need to be requested and accepted per corresponding OIDC configuration.
- Client scope usage conditions, role scopes, and consent (if applicable) must still be verified.

Not every mapper belongs in a default scope. Rarely used or sensitive data should be issued under an appropriate minimal contract rather than emitted in every session.

### Output types

Check whether the mapper is enabled for access token, ID token, or UserInfo. An application reading the access token will not automatically see a claim configured only for UserInfo.

Conversely, emitting claims across all outputs just to avoid choosing can cause data to spread unnecessarily.

## 13. Combined payload example and how to read it

Suppose mappers and allowed scopes produce an illustrative access token:

```json
{
  "iss": "https://sso.example.internal/realms/company",
  "sub": "user-8f42",
  "aud": ["orders-api"],
  "realm_access": {
    "roles": ["employee"]
  },
  "resource_access": {
    "orders-api": {
      "roles": ["order-reader"]
    }
  },
  "groups": ["/departments/operations"],
  "employee_id": "000042",
  "tenant_ids": ["tenant-a"]
}
```

The application should interpret it per contract:

| Data | Valid conclusion | Conclusion not automatically implied |
|---|---|---|
| `employee` | Subject holds the corresponding realm role in this token | Permitted to perform all employee actions |
| `order-reader` under `orders-api` | Has read action permission per API policy | Permitted to read all orders of every tenant |
| Operations group | Membership represented by mapper | Holds all permissions of any similarly named group |
| `employee_id` | Business code per configured source | Globally unique key that never changes |
| `tenant_ids` | One membership input if source is authoritative | Any resource belongs to tenant-a or every action is allowed |

The API must verify the token before using claims, including issuer, audience, and relevant conditions. Decoding JSON for inspection is not verification.

Identities should be linked using stable mechanisms per contract, typically based on issuer and subject in OIDC while accounting for actual subject configuration. Do not use display names or emails as immutable keys simply because they are human-readable.

## 14. Do not place the entire organizational model into tokens

A user may belong to many groups, hold many roles, or have memberships across hundreds of tenants. Emitting everything bloats tokens, exposes organizational structure, and creates overhead in proxies or token-consuming applications.

Ask whether each claim is needed by the client and receiving API. An API that only needs order-read permission does not necessarily need hiring groups, legacy department codes, or finance system roles.

If memberships are large or change rapidly, consider querying an authoritative service or another architecture-appropriate authorization model instead of cramming everything into a long-lived JWT.

### Signed JWTs do not mean confidential contents

Standard JWT payloads can be read by any party holding the token. Signatures protect integrity; they do not automatically encrypt data.

Do not place passwords, other tokens, OTP codes, unnecessary personal data, or disciplinary notes in claims. Also do not store real tokens in repositories or paste them into public decoders.

## 15. Verifiable configuration workflow

### Step 1: Lock down the schema with applications

Document claim name, type, missing-data handling, write source, and intended purpose. Clearly identify which claims affect authorization decisions.

### Step 2: Prepare test data

Create users with differing roles, groups, and attributes. Use synthetic data to avoid storing real profile tokens in test evidence.

### Step 3: Choose mappers and placement

Use appropriate realm role, client role, group membership, user property, or user attribute mappers. Choose shared client scopes or client-specific configuration per required scope.

### Step 4: Restrict scope and outputs

Check default/optional links, role scope mappings, Full Scope Allowed, audience mappers, and token types. Do not treat a single mapper as the entire token configuration.

### Step 5: Obtain a fresh token

Use the client's real flow, the right subject, and the right scopes. For service accounts, inspect the service identity's data instead of expecting a full employee profile.

### Step 6: Verify schema and behavior

Verify claims have the right type, right namespace, and only permitted data. Then test the API with both allowed and denied cases, including different tenants and unowned resources.

### Step 7: Read back effective configuration

If configuration was created via Admin REST or import tools, inspect the actual mapper after application. Do not look only at the input payload and conclude the server applied every field as intended.

## 16. Recommended test matrix

| Case | What to verify |
|---|---|
| Directly assigned role | Role claim has right scope and namespace |
| Role via group | Indirect permission sources not missed |
| Role via composite | Expands per design; scope not unintentionally too broad |
| Two clients with identically named roles | API does not confuse namespaces |
| Two identically named groups in different branches | Full path or naming rule distinguishes them accurately |
| Single-valued attribute | Claim type matches contract |
| Multivalued attribute with one element | Remains an array if schema requires array |
| Absent attribute | No default value elevates permissions |
| String `false` vs. boolean `false` | Application does not confuse types to grant access |
| User attempts to edit privileged attribute | No unauthorized write paths exist |
| Optional scope not requested | Does not emit data based on false assumptions |
| Mapper enabled only for UserInfo | Not expected in other token types |
| Service account | Claims and roles match service identity |
| Old token after role revocation | API latency and handling mechanisms understood |

Authorization testing should not rely solely on an admin account loaded with roles. Minimal accounts make clear which mapper or permission source is producing the result.

## 17. Diagnosing missing or incorrect claims

### Missing claim

Check sequentially:

1. Are you looking at the right token or output?
2. Was the token issued after the change?
3. Where does the mapper live and is it effective for this client?
4. Was the scope linked and applied properly?
5. Does the source data exist with the exact name and type?
6. If it is a role, is the role effective and allowed within token scope?
7. If it is a group, are you observing actual membership or only inferring from inherited roles?
8. Is any policy or token issuance mode altering output data?

### Incorrect or overly broad claim

Look for mappers with colliding claim names, unexpected default client scopes, broker/federation sources writing data, user-editable attributes, and broad Full Scope Allowed or composite role settings.

Do not fix issues by dumping all roles/groups/attributes into one claim so the app "finds it anywhere." That destroys semantics and increases the risk of misinterpreting permissions.

## 18. Data changes and permission revocation

Changing roles, memberships, or attributes in Keycloak does not directly modify payloads of already issued JWTs.

For example:

```text
09:00  Token has tenant_ids = [tenant-a].
09:05  Membership for tenant-a is revoked at the source.
09:06  API still receives the old token.
```

If the API only validates signature and expiration locally, old data can continue to be accepted for the token's remaining lifetime. Policies must account for this window, especially for privileged permissions or rapidly changing memberships.

Test new tokens, refreshes, sessions, revocation mechanisms, and state-lookup capabilities at enforcement points per architecture. Do not treat a claim disappearing from new tokens as proof all old tokens have ceased to be valid.

If changing claim names or types, a time-bounded transition period may be needed. Do not let applications accept multiple variants indefinitely, as it becomes hard to know which source is authoritative.

## 19. Governing shared mappers

A mapper change can impact multiple applications without modifying any user's roles. For example, changing `tenant_ids` to a string instead of an array can cause APIs to interpret it differently.

Each shared mapper or client scope should have:

- A data contract owner.
- A list of dependent clients and outputs.
- Data sources along with write permissions.
- An agreed schema.
- Tests for missing, single, and multiple values.
- Change, rollback, and old-token handling procedures.

Automation, templates, and Admin Console changes must remain consistent with the official governance source. Evidence should capture masked configurations and results without storing real credentials or tokens for convenience.

## 20. Common mistakes

| Mistake | Correction |
|---|---|
| Having a role in Keycloak means every token has it | Check scopes, mappers, and output types |
| Identically named roles on two clients are the same permission | Preserve client namespace and check the right claim |
| Group paths are immutable identifiers | Manage group structure changes like contract changes |
| Full Scope Allowed filters groups and attributes too | Control individual mappers and data sources separately |
| Self-declared attribute has a signature so it is trustworthy | Protect write permissions and verify authoritative sources |
| Single value turns an array into a string | Keep schemas stable and validate types |
| String `false` treated as safe boolean | Distinguish JSON types and validate data |
| Multiple mappers writing one claim as fallback | Use one clear source; do not rely on override order |
| Tenant claim solves data isolation by itself | API checks resource tenant and action permissions |
| Removing a mapper erases previously issued data | Handle old tokens and application copies separately |

## 21. Self-assessment questions

1. How do output protocol mappers differ from role assignments and identity provider mappers?
2. Why should client IDs be preserved in client role namespaces?
3. What problem do full paths solve when multiple groups share the same name?
4. If a group is renamed, which applications might be affected even though roles did not change?
5. Why might an employee ID need string type instead of number?
6. What conditions must a `tenant_ids` claim satisfy to become a reliable input for authorization?
7. Does disabling Full Scope Allowed automatically limit group claims?
8. When a mapper applies only to UserInfo, where must the data be inspected?
9. What must an API do besides seeing `order-reader` in the payload?
10. Why does editing a shared mapper require checking old tokens and all linked clients?

Good mapping preserves the meaning and trust boundaries of data from source to application. Roles need clear namespaces, groups need agreed identification rules, attributes need stable types and authoritative write permissions. After claims are emitted, applications must still verify tokens and enforce permissions on specific resources.