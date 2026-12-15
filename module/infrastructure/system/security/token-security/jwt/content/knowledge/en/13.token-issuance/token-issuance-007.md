# Validating Claims Schema Before Signing

> **Module:** `SECURITY_TOKEN_SECURITY_JWT` — **Security - JSON Web Token (JWT)**. **Chapter:** Token Issuance. This article applies to JWT systems in general, independent of programming language, library, or framework.

## 1. Why Validate Claims Before Signing?

A JWT payload is a set of claims represented as a JSON object. When the issuer signs a token, the issuer attests that the claims in the payload are content it takes responsibility for issuing. The signature protects data integrity after signing; it **does not check whether claims have the right type, right semantics, eligibility, or fit the token type**.

A JWT with a valid signature can still be wrong if the payload:

- is missing profile-required claims;
- uses wrong data types, such as `exp` as a string instead of a NumericDate;
- contains scopes or roles exceeding granted permissions;
- has an `aud` inappropriate for the resource server;
- has conflicting timestamps, e.g., `exp` earlier than `iat`;
- mixes claims across ID tokens, access tokens, and single-use tokens;
- contains arbitrary client-supplied fields, oversized data, or unnecessary sensitive information.

**Schema validation** is the step of verifying that the payload and protected header conform to the structure, data types, value ranges, and semantic constraints defined for the specific token type before signing. It acts as a quality and security gate in the issuance pipeline.

Distinguish:

- **Schema validation:** do the data structure and values comply with the token contract?
- **Authentication:** is the identity evidence or grant valid?
- **Authorization:** is the subject/client granted the requested permissions?
- **Cryptographic signing:** are the payload/header signed with an allowed key and algorithm?

These steps complement each other. A valid schema does not prove a user logged in; a successful user login does not make a schema-invalid payload valid.

## 2. Defining Schemas per Token Type

Do not use one generic schema for all JWTs. Each token type has different purposes, recipients, and verification rules. Before building a payload, the issuer needs to identify the **token profile** and select the corresponding schema.

| Token Type | Purpose | Schema Concerns |
| --- | --- | --- |
| JWT-based OAuth 2.0 access token | For resource servers to make API access decisions | Issuer, subject, audience, timestamps, client, scope/permission, and access token profile |
| OpenID Connect ID token | Convey authentication outcome to the client | Issuer, subject, audience/client, timestamps, nonce when applicable, auth time, and authentication claims |
| JWT assertion | Serve as an assertion in a protocol/authorization flow | Issuer, subject, audience, short lifetime, assertion ID, and protocol constraints |
| Internal JWT | Exchange auth/authz data between components | Custom schema agreed by parties, clear audience and token type |
| Single-use token | Verify a specific action | Subject, purpose, audience, expiry, unique ID, and used-state tracking if required |

For example, an RFC 9068 access token has its own profile and mandates certain claims. An OpenID Connect ID token has different semantics. Never apply one type's schema to another merely because both share the three-part JWT format.

### 2.1. The Schema Contract Must Be Explicit

For each token profile, describe:

1. **Required claims:** claims that must be present.
2. **Optional claims:** claims allowed but not mandatory.
3. **Forbidden claims:** claims prohibited in that profile or audience.
4. **Types:** exact JSON type for each claim.
5. **Formats and ranges:** format, value domains, lengths, element counts, and limits.
6. **Semantic constraints:** logical relationships between claims.
7. **Header constraints:** accepted algorithms, content types, key IDs, and JOSE parameters.
8. **Versioning:** how to evolve the schema without breaking existing recipients.

Schemas should be managed like versioned security configuration, reviewed, and deployed under change control. Never let clients submit schemas or define arbitrary claim fields for the issuer.

## 3. Validating Registered Claims

RFC 7519 defines common registered claim names. Not every claim is mandatory in every JWT; the specific profile determines requirements.

| Claim | Type per JWT | Schema and Semantic Checks |
| --- | --- | --- |
| `iss` | StringOrURI (JSON string) | Value must match configured issuer; non-empty if required by profile |
| `sub` | StringOrURI (JSON string) | Stable subject identifier, valid namespace and allowed length |
| `aud` | StringOrURI or array of StringOrURI | Contains only permitted recipients; non-empty and conforms to audience profile |
| `exp` | NumericDate (JSON number) | Valid expiration timestamp; must be after `iat` if present |
| `nbf` | NumericDate (JSON number) | Validity start timestamp; consistent with `exp` and policy |
| `iat` | NumericDate (JSON number) | Issuance timestamp from trusted clock; not unreasonably in the future |
| `jti` | JSON string | Token identifier matching format and namespace if used by profile |

Key points to note:

- NumericDate is seconds since the Unix epoch, not a datetime string or milliseconds.
- JSON numbers can be integers or decimals; a profile may require integers to simplify comparison.
- `aud` may be a string or an array under JWT; if a profile requires one specific form, the schema must lock that form down.
- `iss` and `sub` are strings with StringOrURI semantics; do not arbitrarily normalize casing in ways that alter identity.
- If a profile requires a claim and it is missing, reject issuance rather than auto-filling a security-significant default value.

## 4. Validating Custom Claims and Permission Claims

Private claims or profile-specific claims may represent scope, role, tenant, client, authentication method, or business context. Because claim names do not enforce types and semantics on their own, the issuer must define a clear contract.

Example:

| Claim | Chosen Type/Format | Rule |
| --- | --- | --- |
| `scope` | String per profile scope syntax | Contains only permissions granted by the policy engine |
| `roles` | Array of strings | Each role is in an allowlist and belongs to the right subject/tenant |
| `tenant_id` | Identifier string | Subject holds active membership in the chosen tenant |
| `client_id` | Client identifier string | Taken from authenticated client, not arbitrary body |
| `amr` | Array of strings per profile | Reflects only authentication methods actually used |
| `acr` | Assurance level string | Value belongs to the level set published by the issuer |
| `auth_time` | NumericDate | Subject's authentication timestamp per protocol semantics |
| `purpose` | Internal enum string | Accepts only purposes defined for single-use tokens |

### 4.1. Allowlists and Claim Sources

Do not place entire user profiles or request bodies into payloads via blind copying. Build claims from a **per-token-profile and per-audience allowlist**:

- Subject-identifying claims come from the authenticated context.
- Permissions come from server-side authorization decisions.
- Audience comes from the resource registry and grant.
- Timestamps come from the issuer's clock and policy.
- Client comes from client authentication.
- Optional claims are added only when backed by a trusted source and needed by the recipient.

A `role` field sent by the client must not turn into a permission claim. Even if the schema restricts `roles` to a fixed enum, the issuer must still verify the user actually holds that role before adding it to the payload.

### 4.2. Avoiding Claim Name Collisions

Custom claim names can collide with registered claims or names used by other profiles. You should:

- use namespaced names or URIs when collision avoidance across organizations is needed;
- document the exact type and meaning of each claim in the contract;
- never alter the semantics of registered claims;
- never use the same claim name with different data types or meanings across audiences.

## 5. Validating the Protected Header

Schema validation does not apply only to the payload. The JWS protected header also needs policy validation.

| Header Parameter | Validation |
| --- | --- |
| `alg` | Must be in the allowlist; compatible with key type and profile |
| `kid` | Bounded string; looked up in trusted key set; not an arbitrary URL/path |
| `typ` | If used by profile, must match the expected token type |
| `cty` | If using nested JWTs or nested content, must follow profile rules |
| `crit` | Every extension marked critical must be supported; reject if unrecognized |
| `jku` / `x5u` | Do not automatically trust token-supplied URLs; use only when explicitly permitted by profile and trust config |

Never let arbitrary headers override algorithm configuration or key selection. Initial headers are unverified data; the issuer builds headers from its configuration, and verifiers use them only within pre-trusted choices.

### 5.1. Header and Payload Must Be Consistent

For example, if the protected header declares `typ` as an access token, the payload must conform to the access token schema. Never issue a token whose header indicates one type while its payload carries claims of another.

With nested JWTs or JWEs, clearly define the outer and inner layers, content type, algorithms, and verification rules for each layer. Never skip outer-layer checks merely because the inner payload has a valid signature.

## 6. Validating Data Types, Formats, and Limits

JSON distinguishes string, number, boolean, null, array, and object. A secure schema must validate exact types rather than implicitly coercing values to "make them pass."

| Data Error | Bad Example | Rule |
| --- | --- | --- |
| NumericDate as string | `"exp": "1900000900"` | Reject if profile requires JSON number |
| Boolean as string | `"email_verified": "true"` | Reject; do not coerce strings into booleans |
| Scope as object | `"scope": {"read": true}` | Reject if profile specifies scope as a string |
| Empty audience | `"aud": []` | Reject when there is no valid recipient |
| Role not in enum | `"roles": ["superuser"]` | Reject or strip per policy; never grant privilege |
| Oversized string | Claim containing megabytes of data | Reject per size limits |
| Null value | `"sub": null` | Disallow for required claims |

Define:

- maximum string lengths;
- maximum element counts in arrays;
- numeric types and allowed ranges;
- enums/allowlists for claims with finite value sets;
- Unicode and control-character rules;
- total payload and header size limits;
- handling rules for null, missing, and unknown fields.

Not every profile needs to reject all unknown custom claims in every scenario. However, for security profiles with strict allowlists, issue only explicitly defined claims. If extensions are permitted, define clear namespaces, processing rules, and limits.

## 7. Validating Cross-Claim Constraints

Some defects can only be caught by comparing multiple claims together. Schemas should not validate each field solely in isolation.

| Constraint | Check |
| --- | --- |
| Time | `exp` must be after `iat`; `nbf` must not conflict with `exp`; TTL within policy |
| Issuer | `iss` must match the issuing issuer configuration |
| Subject | `sub` must tie to the authenticated principal or client/workload per profile |
| Audience | `aud` must be a resource/client permitted by the grant |
| Client and subject | Relationship between `client_id` and `sub` must match client credentials or delegation model |
| Tenant and permissions | `tenant_id` must align with membership and granted scopes/roles |
| Token type | Header `typ` and payload structure must belong to the same profile |
| Authentication claims | `amr`/`acr`/`auth_time` must reflect actual authentication evidence |
| Token purpose | Purpose claim, audience, scope, and lifetime must match the token type |

Example: a token has `scope` `orders:refund` while `aud` points to the Profile API. Field-level schema checks might confirm both fields have valid types, yet semantic constraints must catch that this permission does not match that audience. Likewise, a subject belonging to `tenant-a` must not receive scopes from `tenant-b` membership.

## 8. Handling Duplicate Claims and Ambiguous JSON

In practice, JSON objects can be handled differently by different parsers when a member name appears more than once. For example:

~~~json
{
  "sub": "user-84",
  "scope": "orders:read",
  "scope": "admin"
}
~~~

If components parse JSON inconsistently, the issuer, gateway, and resource server may interpret the payload differently. RFC 7519 requires JWT parsers to handle duplicate claim names in one of two ways: reject objects with duplicate names or use only the last value encountered. To eliminate ambiguity, systems should **reject JSON with duplicate member names** during both JWT construction and verification.

Additional measures:

- Use a vetted JSON serializer; never construct JSON by concatenating strings from inputs.
- Never allow client-sent data to overwrite system-generated claims.
- Detect duplicate keys after normalizing data structures prior to serialization.
- Cap object nesting depth, payload size, and member count.
- Avoid parsers with differing behavior across layers; standardize libraries or run compatibility tests.

## 9. Pre-Signing Validation Pipeline

A reference pipeline:

~~~mermaid
flowchart TD
    A["Identify token profile and audience"] --> B["Collect claims from trusted sources"]
    B --> C["Filter by profile allowlist"]
    C --> D["Check required / optional / forbidden"]
    D --> E["Validate types, formats, and limits"]
    E --> F["Validate cross-claim constraints"]
    F --> G["Validate protected header and token type"]
    G --> H{"Both schema and policy pass?"}
    H -- "No" --> X["Reject issuance, log error safely"]
    H -- "Yes" --> I["Serialize JSON with no duplicate members"]
    I --> J["Sign with configured key and algorithm"]
    J --> K["Return JWT via secure channel"]
~~~

Implementation sequence:

1. Select the versioned schema matching token type, issuer, and audience.
2. Collect data from authoritative sources; never take raw client-proposed payloads.
3. Construct a fresh claim object according to the allowlist.
4. Check required, optional, and forbidden claims.
5. Check types, formats, value ranges, sizes, and Unicode.
6. Check cross-field constraints and authorization decisions.
7. Build the protected header per algorithm, key, and token type configuration.
8. Serialize with a safe JSON serializer; reject duplicate member names.
9. Sign the JWT with the appropriate key.
10. Record audit logs covering profile/schema version, issuer, audience, and outcome; never log raw tokens or secrets.

## 10. Illustrative Access Token Schema Example

The example below is a simple internal contract, not a replacement for specific OAuth/JWT profiles. It describes an access token for the Orders API.

| Claim | Required? | Type | Constraint |
| --- | --- | --- | --- |
| `iss` | Yes | String | Equals configured issuer |
| `sub` | Yes | String | Verified stable ID |
| `aud` | Yes | String | Exactly Orders API |
| `iat` | Yes | Integer NumericDate | Generated by issuer |
| `exp` | Yes | Integer NumericDate | After `iat`, TTL within bounds |
| `jti` | Yes per illustrative profile | String | Fresh token ID, valid format |
| `client_id` | Yes | String | Authenticated client |
| `scope` | Yes | String | Only granted scopes |
| `tenant_id` | For multi-tenant operations | String | Subject holds active membership |
| `email` | No | String | Include only if API needs it |

Valid illustrative payload:

~~~json
{
  "iss": "https://auth.example.net",
  "sub": "user-84",
  "aud": "https://api.example.net/orders",
  "iat": 1900000000,
  "exp": 1900000900,
  "jti": "token-id-random",
  "client_id": "dashboard",
  "scope": "orders:read",
  "tenant_id": "tenant-a"
}
~~~

A schema-invalid payload:

~~~json
{
  "iss": "https://unknown.example.org",
  "sub": null,
  "aud": [],
  "iat": "1900000000",
  "exp": 1899990000,
  "jti": "",
  "client_id": "unregistered-client",
  "scope": "orders:read orders:refund",
  "tenant_id": "tenant-b",
  "role": "superadmin"
}
~~~

Detectable errors:

- Issuer does not match configuration.
- Subject is null.
- Audience is empty/wrong type per schema.
- `iat` is a string.
- `exp` is before `iat`.
- `jti` is empty.
- Client is unverified.
- Scope contains an ungranted permission.
- Tenant mismatches membership.
- Claim `role` is not on the allowlist if undefined by the profile.

## 11. Claims Schema Validation Pseudocode

Pseudocode illustrating separation of schema validation from signing:

~~~text
function validateClaimsForSigning(claims, header, context):
    profile = tokenProfiles.require(
        tokenType = context.tokenType,
        version = context.schemaVersion
    )

    require claims is a JSON object
    require noDuplicateMemberNames(claims)

    require hasRequiredClaims(claims, profile.requiredClaims)
    require containsNoForbiddenClaims(claims, profile.forbiddenClaims)
    require allClaimsAreAllowed(claims, profile.allowedClaims)

    for each claim in claims:
        rule = profile.schema[claim.name]
        require rule.acceptsJsonType(claim.value)
        require rule.acceptsFormatAndRange(claim.value)
        require rule.acceptsLengthAndCardinality(claim.value)

    require claims.iss == context.configuredIssuer
    require claims.sub == context.verifiedSubject
    require audienceIsAllowed(claims.aud, context.allowedAudiences)
    require timeClaimsAreConsistent(claims, context.tokenPolicy)
    require authorizationClaimsAreGranted(claims, context.policyDecision)
    require tenantAndSubjectAreConsistent(claims, context.membership)

    require header.alg in context.allowedAlgorithms
    require header.kid == context.activeSigningKey.kid
    require header.typ is acceptedBy profile

    serialized = safeJsonSerialize(claims, rejectDuplicateNames = true)
    require serialized.length <= profile.maximumPayloadBytes

    return VALID
~~~

When schema validation fails, the issuer must halt issuance and return a safe error. Do not automatically strip bad claims and proceed to sign if removal could alter permission semantics; clearly define which claims are optional and which are required.

## 12. Schema Versioning and Compatibility Management

Token schemas evolve over time as claims are added, policies change, or profiles are upgraded. Changes must be managed deliberately:

- **Additive optional claim:** generally less breaking if recipients ignore unknown claims, but ensure existing semantics do not change.
- **New required claim:** older verifiers may reject new tokens; deploy verifier support before the issuer starts issuing them.
- **Change type or meaning:** an incompatible breaking change; create a new token profile/version or a new claim namespace.
- **Remove claim:** check every consumer still depending on it before stopping issuance.
- **Unknown claim:** each profile must explicitly specify accept or reject; for permission-affecting claims, never infer meaning.

It is not mandatory to add `schema_version` to every JWT. Versioning can be managed in issuer/profile configuration or via distinct token types/namespaces if the protocol requires. If a version claim is added, define how verifiers handle unknown values.

Rollout process for a new schema:

1. Publish the schema/profile and update resource servers.
2. Test new tokens against all relevant consumers.
3. Switch the issuer to issue under the new schema.
4. Maintain validation for the old schema while old tokens remain valid.
5. Retire support for the old schema after the policy transition window ends.

## 13. Schema Testing and Monitoring

Minimum test cases:

| Group | Test Case | Expected Outcome |
| --- | --- | --- |
| Required | Missing `iss`, `sub`, or required claim | Do not sign |
| Type | `exp` is string, `sub` is null, `aud` wrong type | Do not sign |
| Format | Negative/invalid NumericDate, malformed ID | Reject per schema |
| Range | Oversized TTL, overly long scope, too many array elements | Do not sign or enforce defined bounds |
| Semantic | `exp` before `iat`, tenant mismatches subject | Do not sign |
| Authorization | Role/scope claim exceeds granted permissions | Do not sign over-privileged payload |
| Header | `alg` outside allowlist, `kid` not active key | Do not sign |
| Ambiguity | JSON has duplicate member names | Reject |
| Type confusion | ID token built with access token schema or vice versa | Reject |
| Size | Payload/header exceeds limit | Reject |
| Versioning | Consumer does not yet support new schema | Do not roll out issuer before consumers are ready |

Monitor:

- schema failure rate by profile and schema version;
- claims frequently missing or mistyped;
- rejections due to mismatched scope/audience/tenant;
- payloads exceeding size limits or having duplicate members;
- schema drift between issuer and resource servers;
- issuance errors after rolling out a new version.

Logs should record only rule name, profile, schema version, correlation ID, and outcome. Avoid logging full payloads containing personal data or sensitive permissions; never log secrets or raw tokens.

## 14. Mistakes to Avoid

- Checking only that JSON parses without validating schema and semantics.
- Using one generic schema for access tokens, ID tokens, assertions, and single-use tokens.
- Treating a well-typed claim as trustworthy while ignoring data source and authorization decisions.
- Automatically copying request/profile objects into payloads.
- Coercing invalid data types just to make the schema pass.
- Using default values for permission or identity claims when data is missing.
- Failing to validate constraints across `iss`, `sub`, `aud`, timestamps, scope, and tenant.
- Accepting duplicate JSON member names that cause different parsers to interpret payloads differently.
- Not bounding claim sizes and element counts.
- Allowing protected headers to pick arbitrary algorithms or key sources.
- Changing schemas without checking verifier compatibility.
- Thinking a valid schema means the JWT is already secure; proper signing and recipient verification are still required.

## 15. References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims, registered claim names, NumericDate, and duplicate claim name handling.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): separating token types, verifying issuer/audience, and controlling algorithms.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): profile and claim requirements for JWT access tokens.
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259): JSON syntax and notes on duplicate member names.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token claims and verification rules.
- [JSON Schema](https://json-schema.org/): describing JSON data structures and constraints; must be combined with profile semantic and authorization rules.

**Remember:** Before signing a JWT, identify the right profile, validate required/optional/forbidden claims, types and value ranges, cross-field constraints, protected headers, and data limits. A valid schema is a necessary condition for consistent token issuance; it must work alongside authentication, authorization, key management, and recipient verification.