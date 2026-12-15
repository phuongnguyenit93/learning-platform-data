# Protocol mappers: turning attributes into claims

A protocol mapper is a configuration that enables Keycloak to pull data from a defined source and represent that data in protocol messages. In OIDC, the target is usually a claim in the access token, ID token, or UserInfo response. In SAML, the data usually becomes an attribute in the assertion via the corresponding mapper.

A mapper is not merely a field-renaming operation. The designer must decide where the data comes from, whether it is trustworthy for the intended purpose, what type to use, whether it is multivalued, and which clients genuinely need to receive it. A misconfigured mapper can cause an application to misread data or trust a self-asserted value as an organization-verified permission.

This lesson belongs to the **Scopes and mappers** chapter, focusing on the path from user attributes to OIDC claims while noting boundaries with SAML and other mapper types. The content applies to a centralized identity platform, independent of application programming language or security framework.

## 1. The source, representation, and target model

A mapper can be read through three questions:

```text
Source: which value is taken?
Representation: what are the claim name, data type, and structure?
Target: where and to which clients is the data emitted?
```

For example:

```text
Source: user attribute department_code
Claim name: organization.department_code
Type: String
Multivalued: no
Target: access token for clients receiving the corresponding scope
```

The result can be:

```json
{
  "organization": {
    "department_code": "CONTENT"
  }
}
```

The mapper itself does not prove the user belongs to that department. Trustworthiness comes from which system has authority to provision and modify `department_code`.

```mermaid
flowchart LR
    S[Identity or profile source] --> U[User attribute in Keycloak model]
    U --> M[Protocol mapper]
    C[Applied client scope] --> M
    M --> A[Access token]
    M --> I[ID token]
    M --> N[UserInfo if configured]
    A --> R[API verifies and uses claim]
```

Not every mapper emits into all three targets. Each target must be configured and verified independently.

## 2. Distinguishing user properties and user attributes

### 2.1. User properties are built-in fields of the user model

Details such as username, email, first name, or last name can be standard properties of the user. In the Admin API, they usually appear as top-level fields:

```json
{
  "username": "an",
  "email": "an@example.com",
  "firstName": "An",
  "lastName": "Nguyen"
}
```

To map a property, use the mapper type designed for properties or the built-in standard mapper. Do not assume creating a User Attribute mapper named `firstName` will read the property field across all configurations.

### 2.2. User attributes are extended attributes

Extended information typically resides in the `attributes` section of the user representation:

```json
{
  "username": "an",
  "attributes": {
    "preferred_language": ["vi"],
    "department_code": ["CONTENT"],
    "support_regions": ["vn", "sg"]
  }
}
```

Attribute values in this representation are lists of strings. The emitted claim does not have to retain that exact shape: the mapper decides whether to emit a string, a list, or another supported type.

### 2.3. The source name must be exact

The following names should not be assumed automatically synonymous:

```text
preferred_language
preferredLanguage
language
```

Confirm the exact attribute name actually stored in the user model. If data comes from LDAP or an IdP, inspect the inbound mapping layer into Keycloak before debugging the token-issuing mapper.

## 3. Declaring data sources with User Profile

A custom-defined attribute should be managed alongside User Profile configuration and realm policies:

- Is the attribute accepted and stored in the relevant context?
- Can the user view or edit it?
- Which administrators or provisioning systems are allowed to write it?
- Are there validators for format, multiplicity, and valid values?
- Do external providers support reading/writing it?

If the realm restricts unmanaged attributes and the field is not properly declared, adding a mapper will not make source data appear.

For example:

| Attribute | Authoritative source | Self-editable by user? | Claim purpose |
|---|---|---|---|
| `preferred_language` | User | Possible | UI language selection |
| `department_code` | Organizational system | Usually no | Department info per contract |
| `employee_id` | HR system | Not via normal self-service | HR correlation |
| `support_regions` | Provisioning workflow if used to restrict operations | Per specific policy | Operational context or policy input |

Hiding a field from the UI is not enough to prove it cannot be modified via API. For permission-affecting claims, write controls must be enforced server-side.

## 4. Choosing the right mapper type

Different mappers have different sources and purposes:

| Source type | Suitable mapper or mechanism | What to watch out for |
|---|---|---|
| User property | User Property or matching standard mapper | Use the right property and avoid duplicating built-in mappers |
| Extended attribute | User Attribute | Attribute name, type, multiplicity, and edit permissions |
| Role | Role mapper | Considers effective permissions and role issuance scope per configuration |
| Group | Group membership mapper | How names/paths are emitted and scope of info |
| Static value | Hardcoded claim per supported type | Everyone receiving the mapper can get the same value |
| Session data or specialized source | Corresponding mapper if supported | Freshness, lifecycle, and trust source |

Do not use a free-text user-entered attribute to simulate a role just because it is easy to emit as a claim. Roles, profile attributes, and permissions have different governance models.

Custom mappers may be necessary for specialized requirements, but they increase responsibility for compatibility, error handling, and data source control. First determine whether built-in mappers satisfy the contract.

## 5. Choosing claim names and structure

### 5.1. The claim name is a contract with the application

For example:

```text
Source: department_code
Claim: department_code
```

The application reads this exact key. Renaming it to `department` can be a breaking contract change even if the source data has not changed.

Specify the exact name, type, and meaning in integration documentation rather than merely writing `has department info in the token`.

### 5.2. Nested claims

With mappers supporting dot-separated path naming, a name such as:

```text
organization.department_code
```

can produce a nested object:

```json
{
  "organization": {
    "department_code": "CONTENT"
  }
}
```

The application must read the nested object structure properly. Do not assume this is a flat key containing a dot. When using claim names with special characters or complex structures, verify the actual mapper output.

### 5.3. Avoid overwriting protocol-significant claims

Do not use arbitrary attribute mappers to replace `iss`, `sub`, `aud`, `exp`, or other control claims merely for quick integration. These claims have protocol semantics and dedicated configuration mechanisms.

Similarly, do not emit an `email_verified` claim from a user-editable field and treat it as proof of email verification. Verification state must come from an authoritative mechanism.

### 5.4. Avoid multiple mappers writing to the same target

A claim can accidentally be populated by both a client-specific mapper and a mapper in a shared client scope. This makes results unpredictable or dependent on mapper type/configuration.

Maintain one clear owner per claim. If multiple sources contribute, combination rules must be designed and tested rather than relying on assumptions about execution order.

## 6. Data types are not just presentation

### 6.1. Strings differ from booleans and numbers

The following payloads differ:

```json
{
  "employee": "true",
  "approval_limit": "1000"
}
```

```json
{
  "employee": true,
  "approval_limit": 1000
}
```

An application may reject or misprocess a string when expecting a boolean. Do not rely on implicit coercion such as treating any non-empty string as `true`.

Depending on mapper and version, the UI may support types like String, boolean, integer, or JSON. Choose the right type and confirm the result with a newly issued token.

### 6.2. Source validators and mapper types complement each other

Choosing a boolean type does not replace preventing users from writing invalid or unauthorized values. Control source data before conversion.

If the source contains `TRUE`, `1`, `yes`, or invalid values, do not assume every mapper converts them identically. Define canonical formats, validators, and expected error behavior in the contract.

### 6.3. Numeric codes are not necessarily numbers

Values like employee code `00127`, postal codes, or organization codes should remain strings if the digits have no arithmetic meaning. Converting them to numbers can strip leading zeros or hit precision limits in receiving libraries.

Dates also require clear format contracts. A date string does not automatically become a timestamp merely because the claim name contains the word `date`.

## 7. Multivalued attributes

Suppose the source has:

```json
{
  "support_regions": ["vn", "sg"]
}
```

If the contract requires multiple values, configure the mapper as multivalued appropriately so the token can contain:

```json
{
  "support_regions": ["vn", "sg"]
}
```

### 7.1. Do not use delimited strings instead of lists without a contract

This value:

```json
{
  "support_regions": "vn,sg"
}
```

is a single string, not two elements. The application would have to split and handle escaping itself, which is usually harder than using a properly typed array.

### 7.2. Cases with one or zero values

Define clearly:

- Does a single element stay an array or become a scalar?
- When the source is absent, is the claim omitted, an empty array, or another value?
- Are duplicate values allowed?
- Is ordering significant or is it merely a set?

Do not let applications authorize based on the first element if the configuration does not guarantee ordering semantics. Test zero, one, and multiple values.

### 7.3. Large attributes bloat token size

Putting thousands of group or region codes into an access token can exceed header, proxy, or cookie limits in downstream components. Only emit necessary data and consider a dedicated lookup mechanism when data is too large or changes rapidly.

## 8. Choosing targets: access token, ID token, and UserInfo

| Target | Typical purpose | Decision to make |
|---|---|---|
| Access token | Provide evidence and context for target APIs | Does the API actually need this claim? |
| ID token | User authentication details for OIDC client | Does the client need this claim when establishing UX/session? |
| UserInfo | Return info via endpoint per valid token and scope | Should the data be queried instead of always riding inside tokens? |

Do not enable all targets out of habit. A claim used solely for UI display may not need to appear in every access token sent to multiple APIs.

### 8.1. Data inside a token is a snapshot at issuance time

If An changes language from `en` to `vi`, previously issued tokens still retain `en`. Mappers do not modify JWTs already sitting on devices.

Applications must define when to obtain a new token, call UserInfo, or refresh cached profile copies. For permission-affecting claims, design latency tolerances and revocation mechanisms more carefully than for a simple UI preference.

### 8.2. UserInfo does not automatically contain every claim

UserInfo data depends on scopes, mappers, tokens, and corresponding settings. Do not enable a claim in the ID token and assume UserInfo returns the same claim.

When comparing data between an older token and UserInfo called after a change, account for timing and how the source is read. Do not conclude differing values are always a mapper bug.

### 8.3. Other token modes must be checked separately

If a deployment uses lightweight tokens, extended introspection, or version-specific issuance modes, inspect mapper options for those modes. A claim appearing in an evaluation tool or regular token does not prove it appears in every response type.

## 9. Placing mappers on a client or a client scope?

### 9.1. Client-specific mapper

Suitable when only one client requires a custom contract. Configuration easily stays with the application owner, though it can become duplicated if multiple clients need the same data.

Depending on the version, the UI may present client-specific mappers inside a dedicated client scope or the client's corresponding section.

### 9.2. Mapper in a shared client scope

Suitable when multiple clients need the same claims with the same names, types, and sources. The scope can be attached as default or optional as needed.

For example:

```text
Client scope: learning-profile
Mappers:
- preferred_language → preferred_language
- department_code → organization.department_code
```

Attach the scope only to clients that truly need the data. Adding a sensitive claim to a shared scope can expose data to multiple applications without editing any individual client.

### 9.3. Scope application is a prerequisite for the mapper to contribute

If a mapper sits in an optional client scope, check whether the scope is attached and requested properly. If the client scope has role conditions, check whether the user qualifies for that scope to apply.

Not seeing a claim does not necessarily mean the attribute name is wrong. The mapper might simply not have participated in the token issuance under inspection.

## 10. Example configuration in Admin Console

Suppose you need to emit `department_code` for an internal API:

1. Declare and govern the `department_code` attribute in User Profile or an appropriate federated source.
2. Use a test account with value `CONTENT`.
3. Create or select the `learning-profile` client scope per governance workflow.
4. Add a User Attribute mapper for the OIDC protocol.
5. Set the source attribute to `department_code`.
6. Set the target claim name to `organization.department_code`.
7. Choose String type and non-multivalued for this contract.
8. Enable emission to the access token if the API needs it; enable other targets only when needed.
9. Attach the scope to the client in the appropriate association mode.
10. Issue a new token and verify both the claim and API behavior.

Menu names and display options may differ across versions. Match the meaning of source, target, type, and applicability conditions rather than following button positions from an outdated screenshot.

## 11. Example mapper via Admin REST API

Below is the shape of a request to add a User Attribute mapper to a client scope. IDs in the URL are confirmed internal IDs, not necessarily scope names.

```http
POST /admin/realms/{realm}/client-scopes/{client-scope-id}/protocol-mappers/models HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Content-Type: application/json

{
  "name": "department-code-claim",
  "protocol": "openid-connect",
  "protocolMapper": "oidc-usermodel-attribute-mapper",
  "config": {
    "user.attribute": "department_code",
    "claim.name": "organization.department_code",
    "jsonType.label": "String",
    "multivalued": "false",
    "access.token.claim": "true",
    "id.token.claim": "false",
    "userinfo.token.claim": "false"
  }
}
```

Values inside `config` in this representation use strings per the mapper configuration structure. This request does not create the source attribute, does not attach the scope to any client, and does not grant permissions to users.

Before creating, inspect existing mappers to avoid adding another mapper writing to the same target claim. After saving, read back the configuration and issue a token through the real flow. Automation should not check only for a successful write response and assume the token contract is right.

## 12. A testable claim contract

Instead of vague descriptions, write:

```text
Claim: organization.department_code
Type: string
Source: department_code attribute provisioned by organizational system
User self-editable: no
Target: access token for clients attached to learning-profile
When source missing: application must not default to a high-privilege department
Meaning: department code for contract matching; does not replace all permission checks
Freshness: as of token issuance time and system update mechanisms
```

If the application uses the claim to scope data, add resource validation, caching rules, and invalid-value handling. Do not turn a descriptive attribute into a license to access all data with that code merely because the claim is present.

## 13. Verification and troubleshooting

When a claim is missing or has the wrong type, check in order:

1. Right realm and right account?
2. Does the source value exist?
3. Is it a user property or a user attribute?
4. Is the source name an exact match?
5. Do User Profile/providers accept and store the value?
6. Is the mapper inside an applied scope?
7. Are default/optional scope and usage conditions right?
8. Right token type and mapper target flags?
9. Are JSON type, multivalued setting, and nested claim name right?
10. Is another mapper writing to the same target?
11. Was the token issued after the change?
12. Is the application reading the right structure and using its own cache?

Use scope/token evaluation tools if provided by your version to aid observation, then test the real flow. Do not paste production tokens into public decoder tools. Decoding a payload also does not replace signature and token-condition verification.

### Cases to test

| Case | Result to confirm |
|---|---|
| Attribute with one valid value | Claim has right name and type |
| Attribute absent | Application handles missing data per contract |
| Attribute with multiple values | No accidental element loss or array-to-string conversion |
| Unconvertible data | Predictable error handling; no unsafe default privilege grant |
| Optional scope not requested | Mapper does not contribute as when scope applies |
| Mapper enabled only for access token | ID token/UserInfo do not receive the claim by default |
| User tries to edit unauthorized field | Server rejects unauthorized change |
| Two mappers sharing target | Duplicate configuration detected and resolved |
| Source data changes after token issuance | Old token keeps snapshot; update mechanism understood |
| Multiple clients sharing scope | Only authorized clients receive needed data |

## 14. Security and personal data boundaries

A signed token is not encrypted by default. Parties holding a JWT can generally read its payload when signed under standard configurations.

Do not place passwords, OTP seeds, client secrets, private keys, or unnecessary data into claims. For emails, employee IDs, organization codes, or other sensitive data, emit them only to clients and resources that need them.

Mappers are also not the right place to stuff an entire user profile. Large tokens increase transmission overhead, hit infrastructure limits, and make tracking copies across systems harder.

If a claim relates to tenants or approval authority, verify authoritative sources and enforcement points. Keycloak's signature proves the token was issued per Keycloak configuration; it does not turn a self-declared attribute into organization-verified truth.

## 15. With SAML and other contracts

SAML mappers can convert data into attributes inside assertions with appropriate attribute names, formats, and multiplicity rules. Do not copy OIDC claim settings and assume a Service Provider reads the same structure.

Regardless of protocol, establish:

```text
Authoritative source
→ mapping rules
→ output name and data type
→ authorized recipients
→ how recipients consume and validate it
```

When renaming or changing data types, assess dependent applications. A controlled transition period may be needed, but do not keep two conflicting claims indefinitely without clear precedence rules.

## 16. Lab exercise

In a test realm, create three attributes:

```text
preferred_language: single string
support_regions: multiple strings
employee_code: string that may begin with 0
```

Create client scopes and appropriate mappers, then perform:

1. Issue a token with complete data.
2. Check JSON types and how the application reads them.
3. Remove one source attribute and test missing-data handling.
4. Change `support_regions` from single to multiple values.
5. Verify `employee_code` preserves leading zeros.
6. Issue tokens with and without the scope applied.
7. Compare access token, ID token, and UserInfo per target settings.
8. Modify an attribute and compare the old token with a new token.

The expected outcome is being able to explain where each claim originates, why it has that type, which clients receive it, and whether users can influence the source. When this path is clear, protocol mappers become a verifiable data contract rather than a set of checkboxes tweaked until a token looks right.