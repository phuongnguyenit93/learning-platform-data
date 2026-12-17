# Custom Claims and Data Contracts

In OpenID Connect (OIDC), a **claim** is an attribute describing the subject, authentication session, or token issuance context. Standard claims such as `sub`, `name`, `email`, and `email_verified` have standardized meanings. When an application needs additional custom data such as an organization ID, employee ID, business group, or membership tier, the OpenID Provider (OP) can supply **custom claims**.

Custom claims are useful only when the client and provider agree on a **data contract**: claim name, meaning, data type, issuing source, presence conditions, delivery channel, update mechanism, trust scope, and privacy policy. If both parties agree only on the name without agreeing on semantics, a value like `role: "admin"` can be interpreted differently and lead to incorrect permission grants.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, claims bridge identity authentication with information exchange between the application and provider. The module distinguishes OAuth 2.0 for authorization from OIDC for authentication, applying to web, mobile, and services. Since this is general security content, the examples and principles below do not depend on Java, Spring, or Spring Security.

## 1. What Are Claims and Where Do They Live?

A claim is a name/value pair in the set of information issued or returned by an OP. In OIDC, claims commonly appear in:

- **ID token:** contains claims about the issuer, subject, receiving client, and authentication event. The OIDC client verifies the ID token before using claims to establish identity or a session.
- **UserInfo response:** an OIDC endpoint returning claims about the user when the client sends an appropriate access token. The client must verify that `sub` in UserInfo matches `sub` in the verified ID token.
- **Access token:** may contain claims for the resource server, especially when the access token is a JWT. These claims serve API access decisions; clients must not assume every access token is a JWT or shares the same structure.
- **Profile data from a dedicated API:** an application may retrieve business information from an API after obtaining an access token. That data does not automatically become an OIDC claim.

A claim does not have the same meaning just because it appears inside a JWT. The recipient and purpose of the token determine which component is permitted to use the data. The client uses the ID token to verify login; the resource server uses the access token to check resource access permissions.

## 2. Standard Claims and Custom Claims

OIDC defines standard claims so providers and clients can exchange information with unified semantics. For example:

| Standard claim | Typical type | Meaning |
|---|---|---|
| `iss` | string | Issuer that issued the token |
| `sub` | string | Subject identifier within the issuer scope |
| `aud` | string or array | Intended token recipient |
| `exp`, `iat`, `auth_time` | number | Expiration time, issued-at time, and authentication time |
| `name` | string | Full display name |
| `given_name`, `family_name` | string | Given name and family name |
| `preferred_username` | string | Preferred display username |
| `profile`, `picture`, `website` | string | Profile, picture, and website URIs |
| `email` | string | Email address |
| `email_verified` | boolean | Provider verified control of email per its process |
| `phone_number` | string | Phone number in an agreed format |
| `phone_number_verified` | boolean | Provider verified the phone number |
| `birthdate` | string | Date of birth in the OIDC-specified format |
| `locale`, `zoneinfo` | string | Locale/region and time zone |
| `address` | object | Address containing subfields such as `street_address`, `locality`, `region`, `postal_code`, `country` |
| `updated_at` | number | Timestamp when profile info was updated, expressed in Unix time |

A **custom claim** is an additional claim agreed upon by the provider and client to serve a specific need. Example in a learning platform:

```json
{
  "https://claims.example.org/learning/tenant_id": "org-482",
  "https://claims.example.org/learning/member_type": "instructor",
  "https://claims.example.org/learning/course_groups": ["networking", "security"],
  "https://claims.example.org/learning/account_status": "active"
}
```

The URI-formatted names in the example are namespace identifiers to reduce the risk of name collisions across organizations. This URI is not necessarily an endpoint for the client to fetch. The values are illustrative; the provider must define the authoritative data source and official meaning of each claim.

### Never Redefine Standard Claim Meanings

Do not reuse a standard claim name for custom data with a different meaning. For example, do not use `email_verified` to represent whether an administrator approved an account, because a client may misinterpret it as email verification status. Create a custom claim with its own name and a clear description of its meaning.

## 3. Distinguishing Scopes and Claims

Scopes and claims are related but not synonymous:

- **Scope** is a permission or permission group that the client requests and the AS can grant. Scopes are typically used to determine the types of data or operations a client is allowed to access.
- **Claim** is a specific piece of data returned in the ID token, UserInfo, or access token per the provider's contract.

For example, the `profile` scope can allow a client to request a group of standard profile claims such as `name`, `family_name`, `given_name`, `picture`, or `locale`. The `email` scope relates to `email` and `email_verified`. However, requesting a scope does not guarantee the provider will return every claim in every situation; data may be missing, not provided by the user, restricted by consent, or withheld by provider policy.

| Component | Question it answers | Example |
|---|---|---|
| Scope | Which permission group was the client requested/granted? | `openid profile email courses.read` |
| Claim | What is the specific attribute value? | `email_verified: true`, `tenant_id: "org-482"` |
| Consent | Which permissions did the user or policy approve? | Allow application to read basic profile |
| Authorization policy | Is the subject allowed to perform the action on a specific resource? | Instructor may edit course content they are responsible for |

Never infer administrative privileges merely from the presence of a claim. The resource server must still verify the access token, scopes, tenant, relationship to the resource, and business policy.

## 4. Data Contracts for Custom Claims

Before issuing custom claims, the provider and client need to document a contract clearly enough for both sides to interpret them identically. The contract should capture at least the following:

| Contract attribute | Content to agree upon | Example |
|---|---|---|
| Claim name | Unique name, namespaced if needed | `https://claims.example.org/learning/tenant_id` |
| Definition | Exact business meaning | Identifier of the tenant the active identity belongs to |
| Data type | string, boolean, number, array, or object | `string` |
| Structure | Format, subfields, cardinality, and limits | Single tenant ID, not a list |
| Data source | Authoritative system producing the value | Organization directory |
| Responsible owner | Data-owning team and provider operations team | Identity team |
| Presence condition | When the claim is present, empty, or omitted | Present only when the account belongs to a verified tenant |
| Delivery channel | ID token, UserInfo, access token, or dedicated API | UserInfo and access tokens intended for the organization API |
| Audience and purpose | Which components are allowed to use the claim | Learning API of the matching tenant |
| Scope/consent | Which permissions are needed to receive the claim | `tenant.profile.read` |
| Freshness | When the value updates and how tokens reflect changes | Syncs within minutes; old tokens retain values until expiry |
| Trust | How to verify issuer, signature, and data source | Accept only from registered organization issuers |
| Privacy | Purpose, classification, and retention period | Do not use tenant ID for tracking outside service purposes |
| Versioning | How to change without breaking existing clients | Add new claim before deprecating old claim |
| Errors | Behavior when data is absent or the source fails | Omit optional claim; reject tenant-required operations if undetermined |

The contract must clearly answer: "Who issues it?", "Who may use it?", "What does the value mean?", "When is the value updated?", and "What must the application do if the claim is missing?". These questions matter more than merely agreeing on a JSON string.

## 5. Naming Conventions and Namespacing

Claim names should be stable, meaningful, and avoid colliding with standard claims or claims defined by other systems. For custom claims likely to be used by multiple applications, an organization-controlled URI namespace can be used, for example:

```text
https://claims.example.org/identity/employee_id
https://claims.example.org/organization/tenant_id
https://claims.example.org/learning/member_type
```

Avoid overly generic names such as `role`, `type`, `status`, `group`, or `id` without a namespace and concrete definition. Two providers may use `role` with different meanings: one describes an organizational role, the other an application role. Clients should not guess semantics from the name.

Naming conventions should be consistent in lowercase, underscores, or agreed rules. Do not arbitrarily rename claims after clients have integrated. If a change is required, use a compatibility phase: issue the new name, support both during a transition window, update clients, measure usage, and only then retire the old name.

## 6. Data Types, Structure, and Valid Values

The contract must specify exact data types. Never implicitly convert between string, boolean, and number.

Valid example per contract:

```json
{
  "https://claims.example.org/learning/active": true,
  "https://claims.example.org/learning/seat_limit": 120,
  "https://claims.example.org/learning/member_type": "instructor",
  "https://claims.example.org/learning/course_groups": ["security", "networking"]
}
```

If a claim is defined as boolean, clients should not accept string values like `"true"`, `"yes"`, or `"1"`. If it is a number, specify whether negative numbers, decimals, and maximum bounds are allowed. For arrays, specify whether duplicate elements are allowed, whether order matters, and maximum item count. For objects, document the schema of each subfield.

Conceptual schema example for a membership claim:

```json
{
  "type": "object",
  "required": ["member_type", "active"],
  "properties": {
    "member_type": {
      "type": "string",
      "enum": ["learner", "instructor", "administrator"]
    },
    "active": { "type": "boolean" },
    "organization_id": { "type": "string", "minLength": 1 }
  },
  "additionalProperties": false
}
```

This is a schema example to illustrate a contract, not a rule that every OIDC custom claim must use JSON Schema. Each attribute can be placed as a separate claim or grouped in an object; the choice must be consistent across provider, client, and system validation capabilities.

### Missing, Null, and Empty Have Different Meanings

The contract must specify how to interpret these states:

- Absent claim: the provider did not supply it, the client lacks permission, the data does not apply, or policy omitted it.
- Claim with `null` value: use only if the contract permits it and defines a specific meaning.
- Empty string or empty array claim: may mean "known to have no value", distinct from not provided.
- Claim with a default value: use only when the provider guarantees that value is business-accurate; never default a missing status to `active` or elevated permissions.

For claims determining tenant, account status, or access permissions, missing data should typically cause operations requiring that data to be rejected. Never infer a default tenant or permission when a claim is absent.

## 7. Choosing Where to Issue Claims: ID Token, UserInfo, or Access Token

Do not put every claim into every token. Choose the channel based on the recipient and intended use.

| Channel | When appropriate | Notes |
|---|---|---|
| ID token | Claims needed by the client to establish identity or login context | Token intended for the client; may be stored in session; limit unnecessary personal data |
| UserInfo | Profile claims fetched on demand with an appropriate access token | Verify `sub` matches ID token; request only necessary data |
| Access token | Claims needed by the resource server to enforce permissions or route safely | Audience must be the API; avoid redundant personal data; do not assume opaque tokens have readable claims |
| Dedicated profile API | Large, frequently changing, or paginated business data | Use an appropriate access token; apply authorization and data controls at the API |

For example, `name` or `preferred_username` may be useful for the client UI; `tenant_id` or API permissions may be needed by the resource server; long course lists should be fetched from an API instead of stuffing them into the ID token. The ID token generally needs to remain compact and stable for the client to verify login.

### The Claims Request Parameter in OIDC

OIDC supports the `claims` parameter for clients to request specific claims in the ID token or UserInfo, if supported by the OP. Conceptual example:

```json
{
  "userinfo": {
    "https://claims.example.org/learning/member_type": {
      "essential": true
    },
    "https://claims.example.org/learning/organization_id": null
  },
  "id_token": {
    "auth_time": { "essential": true }
  }
}
```

`essential` indicates that the client marks the claim as essential for the request within the OP's capabilities; it does not force the OP to disclose data or bypass consent/policy. The OP may not support custom claims or may be unable to supply a value. Clients must handle missing claims according to the contract, rather than treating a sent request as a guarantee the data will be present.

Discovery Metadata may publish `claims_supported`, but this is informational about provider capabilities, not a substitute for client registration, scopes, consent, or actual access checks.

## 8. Claim Origin and Trustworthiness

A claim is trustworthy only when the client verifies its issuing source and context. For ID tokens, the client must verify signature, issuer, audience, expiration, and other OIDC conditions before trusting claims. For UserInfo, the client must call the trusted issuer's exact endpoint using an appropriate access token and verify that `sub` matches the ID token. For access tokens, the resource server must verify the token according to its token type and configured policy.

Important rules:

- Never accept custom claims from query parameters, forms, arbitrary headers, or user-supplied input and treat them as OP-verified claims.
- Never take the issuer from an unverified token to automatically select metadata/JWKS.
- Never treat claims in a token intended for another client as data usable by the current application.
- Never trust `role`, `groups`, or `tenant_id` solely because the claim name looks familiar; verify the issuer and semantics.
- Never rely on stale claims indefinitely when source data has changed; understand token lifetimes, caching, and sync latency.
- When real-time permission checks or rapidly changing state are needed, use an appropriate lookup/authorization mechanism instead of relying solely on static claims in long-lived tokens.

### Claims Are Not Automatically Permissions

A custom claim `member_type: "instructor"` describes the membership type according to the issuing source. It does not automatically mean that person can edit every course. The API still needs to verify that the person belongs to the right tenant, the course falls under their scope of responsibility, the account status is still active, and the action is allowed.

A claim can be one input to an authorization policy, but the final decision must consider the resource, action, tenant, current state, and business rules.

## 9. Mapping Claims Between Provider and Application

In practice, claim names from an IdP may differ from field names in the application system. A documented mapping layer is needed instead of letting each component guess.

Example:

| Claim from provider | Normalized internal field | Mapping rule |
|---|---|---|
| `sub` | `external_subject` | Preserve verbatim per issuer; do not convert to email |
| `email` | `email_address` | Normalize per policy; do not treat as an immutable identifier key |
| `email_verified` | `email_is_verified` | Accept boolean only; do not auto-convert strings |
| `https://claims.example.org/learning/tenant_id` | `tenant_id` | Accept only from an issuer trusted by the tenant |
| `https://claims.example.org/learning/member_type` | `membership_type` | Map to agreed enum; handle unknown values safely |
| `https://claims.example.org/learning/course_groups` | `course_groups` | Validate array, element limits, and tenant context |

The mapping must specify behavior when a claim is absent, has the wrong type, or has an unknown value. Never silently turn an unknown value into a privileged default role. If the provider changes structure, the client should detect it via validation and log sanitized errors.

### Stable Identity

In OIDC, the external identifier key should be based on the `(iss, sub)` pair. `sub` is unique only within the issuer scope and may be a pairwise subject, meaning the same person can have different `sub` values across clients/sectors. Never use email or display name as the sole linking key. If multiple identities must be linked, a workflow proving control over each identity is required.

## 10. Versioning and Contract Changes

Custom claims may be consumed by many applications. Changing a claim's name, type, or meaning can break live clients or create authorization vulnerabilities. Versioning and compatibility processes are needed.

### Compatible Changes

Generally lower risk when:

- Adding a new optional claim that existing clients can ignore.
- Adding a new enum value if clients are already designed to reject or safely handle unknown values.
- Adding an optional field inside an object when the schema/clients allow extension.
- Improving descriptions or documentation without changing semantics.

### Potentially Breaking Changes

- Renaming a claim without issuing the old name during a transition period.
- Changing data types, such as string to array or boolean to string.
- Changing the meaning of `active`, `role`, `tenant_id`, or a permission claim.
- Changing the authoritative data source or issuance conditions without notice.
- Dropping a required claim that clients rely on for access decisions.
- Changing `sub` or issuer rules such that account links no longer match.

### Safe Change Process

1. Identify clients/APIs consuming the claim and assess impact.
2. Define the new name, type, semantics, and version in the contract.
3. If renaming or restructuring, issue the new claim alongside the old claim during a transition window.
4. Update clients to read the new claim, record telemetry, and test both formats.
5. Monitor usage of the old claim and confirm clients have migrated.
6. Announce the deprecation date for the old claim, then remove it as scheduled.
7. Maintain change history and rollback capability.

Do not change the meaning of an existing claim in place just because the name stays the same. If semantics change significantly, create a new claim or a new contract version.

## 11. Privacy and Data Minimization

Claims may contain personal data, work data, or sensitive information. Once a claim is placed into an ID token/access token, it can persist in logs, memory, caches, backups, or user devices until it expires and is purged per data lifecycle policies.

Apply these principles:

- Issue only claims genuinely needed for the stated functionality and purpose.
- Use appropriate scopes and consent; avoid requesting broad `profile`, `email`, or personal rights unless needed.
- Avoid putting date of birth, address, phone number, employee ID, or sensitive data into the ID token just for display convenience.
- For large or frequently changing data, use a controlled dedicated API instead of stuffing it into tokens.
- Never write full tokens or sensitive claims into logs, analytics, crash reports, or tickets.
- Set appropriate token lifetimes and claim retention policies; delete data when the retention purpose ends.
- Restrict claim sharing across tenants or applications lacking a trust relationship.
- Provide mechanisms to update or revoke data when the source data changes.

User consent does not replace the obligation to comply with data protection policies and least privilege. The provider may refuse to issue claims if there is no valid basis or policy allowance.

## 12. Example Claim Contract for a Learning Platform

Suppose an organization wants clients to know which tenant a user belongs to and what membership type they hold. The contract can define:

| Claim | Type | Required | Source | Channel |
|---|---|---|---|---|
| `https://claims.example.org/learning/tenant_id` | string | Yes for tenant APIs | Verified organization directory | Access token for tenant APIs or UserInfo per policy |
| `https://claims.example.org/learning/member_type` | enum string | Yes for role-based features | Membership management system | Access token for consuming APIs |
| `https://claims.example.org/learning/course_groups` | array of string | No | Course assignment system | Dedicated API if list is long; claim only if small and stable |
| `email` | string | No | Identity profile | UserInfo or ID token per scope/policy |
| `email_verified` | boolean | No | OP email verification flow | UserInfo or ID token per scope/policy |

The client requests the `openid` scope to use OIDC and organization-defined scopes to access tenant APIs. The OP issues claims only according to client, scope, consent, and policy. The API checks the access token's signature/issuer/audience, then checks the tenant ID and permissions on the specific course.

An illustrative token may contain:

```json
{
  "iss": "https://id.example.org",
  "sub": "pairwise-subject-72a1",
  "aud": "https://api.example.org/learning",
  "exp": 1796375100,
  "scope": "courses.read",
  "https://claims.example.org/learning/tenant_id": "org-482",
  "https://claims.example.org/learning/member_type": "instructor"
}
```

This is an illustrative JWT access token, not an ID token. The API is the intended audience in this example. Do not use this payload if signature, issuer, audience, expiration, and token policy have not been verified.

## 13. Claim Exchange and Contract Verification Flow

```mermaid
sequenceDiagram
    participant C as OIDC Client
    participant OP as OpenID Provider
    participant API as Resource Server
    C->>OP: Authorization request: openid + scope + claims (if needed)
    OP->>OP: Authenticate user, consent, and claim policy
    OP-->>C: Authorization code
    C->>OP: Token request: code + PKCE verifier
    OP-->>C: ID token and access token
    C->>C: Verify ID token and read claims intended for client
    C->>API: Request with access token intended for API
    API->>API: Verify token, audience, scope, and custom claims per contract
    API->>API: Check permissions on specific tenant/resource
    API-->>C: Result or access denied
```

This flow separates responsibilities: the OP authenticates and issues claims; the client verifies the ID token and uses claims for their intended purpose; the resource server verifies the access token and decides resource permissions. No component may skip checks just because a claim looks valid.

## 14. Common Mistakes When Designing Custom Claims

| Mistake | Consequence | Prevention |
|---|---|---|
| Using generic, unnamespaced claim names | Name collisions or differing semantics across providers | Use stable names and organization-owned namespaces |
| Using standard claims for custom meanings | Clients misinterpret them per the standard | Create dedicated custom claims; never redefine standard claims |
| Not defining data types | Clients mishandle string, boolean, number, or array | Document type, cardinality, limits, and validation in the contract |
| Putting every claim in the ID token | Large tokens, data exposure, and higher storage risks | Choose ID token, UserInfo, access token, or API by audience/purpose |
| Treating claims as absolute permissions | APIs may grant access to the wrong resources | Check scopes, tenant, resource relationships, and policies at the API |
| Trusting claims from unverified tokens | Data could be tampered with or come from another issuer | Verify signature, issuer, audience, expiration, and token type |
| Using email as a stable identifier | Mis-linking when email changes or is reused | Use the `(iss, sub)` pair |
| Assuming claims are always present | Application crashes or grants default permissions when data is missing | Define optional/required rules and absence behavior |
| Changing claim type/meaning without versioning | Existing clients mishandle values or open unintended access | Compatible changes, parallel issuance, and deprecation |
| Putting unnecessary sensitive data in tokens | Data leakage via devices, logs, or backups | Data minimization and controlled APIs |
| Using large array claims for rapidly changing data | Bloated tokens that quickly go stale | Fetch data from APIs or check permissions online |
| Treating `claims_supported` as a data delivery guarantee | Clients make wrong assumptions about provider capabilities | Check scopes, consent, client policy, and actual responses |

## 15. Custom Claim Contract Checklist

- Is the claim name namespaced, stable, and free of collisions with standard claims?
- Is the business definition clear enough for both teams to understand identically?
- Are data type, cardinality, enums, size limits, and format explicitly documented?
- Are the authoritative data source, owner, and update process defined?
- Are presence, absence, null, and empty conditions described?
- Is the claim issued in the right place: ID token, UserInfo, access token, or dedicated API?
- Are audience, issuer, client, tenant, and usage purpose restricted?
- Have the scopes/consents required to receive the claim been agreed upon?
- Do clients/resource servers verify tokens before trusting claims?
- Are permission claims used as a policy input rather than replacing resource checks?
- Is UserInfo `sub` verified to match the ID token?
- Are identities linked by `(iss, sub)` instead of email?
- Are versioning, backward compatibility, deprecation, and rollback procedures defined?
- Is personal data minimized, protected, and deleted when retention purpose ends?
- Are there tests for missing claims, wrong types, unknown values, wrong issuer, wrong audience, and stale data?

## 16. Reference Standards

- **OpenID Connect Core 1.0:** standard claims, UserInfo, the claims request parameter, and claim handling rules.
- **OpenID Connect Discovery 1.0:** metadata such as `claims_supported`, endpoints, and published provider capabilities.
- **JSON Web Token (JWT) – RFC 7519:** claim structure, registered/public/private claim names, and token interpretation.
- **OAuth 2.0 – RFC 6749:** scopes and access rights in the authorization framework.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** token protection principles and privilege limitation in modern OAuth deployments.

Custom claims are part of the trust contract between the provider and applications. When names, types, issuing sources, audiences, purposes, freshness, and missing-data behavior are agreed upon, systems can extend identity information while preserving compatibility, privacy, and access control.
