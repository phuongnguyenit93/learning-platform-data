# Required Claims, Data Types, and Value Bounds

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** Token Contracts  
> **Scope:** JWT claim and data rules at the protocol/system level, independent of Java, Spring, or any specific framework.

A JWT carries a set of **claims** (assertions/attributes) represented as JSON. A valid signature only proves the data is protected by the token's cryptographic mechanism; it does not prove that every claim is present, has the correct data type, falls within valid bounds, or fits the requested operation.

For example, an API may receive a properly signed token that nevertheless:

- Lacks **exp**, even though the access token contract requires an expiration time.
- Has **aud** as a JSON object instead of a string or array of strings.
- Sends **exp** in milliseconds whereas JWT NumericDate is measured in seconds.
- Has **scope** as an array instead of a string under the OAuth JWT access token profile.
- Has an empty **sub**, an excessively long **jti**, or a validity lifetime exceeding policy.

These cases must be rejected under the contract. Issuers and recipients must agree on **which claims are required, which data types are valid, how values are bounded, and how unrecognized claims are handled**.

## 1. Claims in a JWT and Profile-Specific Requirements

A JWT payload is a JSON object containing name/value pairs. Claim names are strings; values can be JSON strings, numbers, booleans, objects, arrays, or null. However, **each registered or profile-defined claim has its own specific type and semantics**. Do not treat every JSON type as valid for every claim.

### 1.1. Not Every Registered Claim Is Mandatory in Every JWT

RFC 7519 defines registered claim names such as **iss**, **sub**, **aud**, **exp**, **nbf**, **iat**, and **jti**. Defining a claim in the RFC does not mean all JWTs must contain all of those claims. They become mandatory when required by a token profile or application contract.

| Claim | Defined data type | Meaning | Rule typically required by contracts |
|---|---|---|---|
| **iss** | String | JWT issuer | Mandatory; must exactly match a trusted issuer |
| **sub** | String | Subject the JWT is about | Mandatory if the token represents a user/service; non-empty with clear identification rules |
| **aud** | String or array of strings | Intended recipients | Mandatory; must contain the exact audience of the receiving endpoint |
| **exp** | NumericDate (JSON number) | Time when the token expires | Typically mandatory for access tokens; reject when current time is equal to or after exp |
| **nbf** | NumericDate (JSON number) | Time before which the token must not be accepted | Mandatory if required by profile; reject before this timestamp |
| **iat** | NumericDate (JSON number) | Time at which the token was issued | May be mandatory; used to check freshness and token age per policy |
| **jti** | String | Unique identifier for the JWT | Mandatory when needed for replay protection, revocation, or per-token tracing |

Standard claims may be omitted if neither the contract nor the protocol requires them. Conversely, when a contract declares a claim mandatory, a token missing that claim must be rejected—never auto-fill a default value to “make it valid”.

### 1.2. Requirements Depend on the Token Profile

Certain specific profiles establish their own mandatory claim sets:

| Profile / token type | Example mandatory claims or specific rules | Meaning |
|---|---|---|
| General JWT (RFC 7519) | No single mandatory business claim set applies to all JWTs | Applications define their own appropriate contract |
| OAuth 2.0 JWT Access Token (RFC 9068) | **iss**, **exp**, **aud**, **sub**, **client_id**, **iat**, **jti**, and **typ** per profile | Resource server must verify all profile requirements |
| OpenID Connect ID Token | **iss**, **sub**, **aud**, **exp**, **iat**; **nonce** when required; additional conditions like **azp** per case | Relying party validates per OIDC rules |
| Custom password reset token | E.g., **iss**, **sub**, **aud**, **exp**, **jti**, **purpose** | Claims and rules must be specified by the application contract |

Do not take one profile's claim list and apply it verbatim to every JWT. For instance, **client_id** is mandatory in the RFC 9068 profile, but is not a mandatory registered claim for all JWTs under RFC 7519.

## 2. Data Types and Rules for Each Claim

### 2.1. String: iss, sub, jti, client_id, and Identifiers

Identifier claims are typically strings:

- **iss:** exact match against the issuer identifier in trusted configuration.
- **sub:** subject identifier within the issuer's scope. If multiple issuers may issue the same **sub** value, scope the subject identity by issuer context (typically the **iss + sub** pair).
- **jti:** token identifier. If used for replay protection, it must have sufficient uniqueness within the controlled scope and be stored/checked for an appropriate duration.
- **client_id:** OAuth client identifier in profiles that use this claim.
- **purpose / token_use:** if custom claims, specify valid strings, case sensitivity, and where they are checked.

A contract should additionally specify:

1. Whether an empty string is allowed (usually no).
2. Minimum/maximum length as needed.
3. Character set or format if the claim is structured, such as a URI or identifier code.
4. Whether matching is case-sensitive.
5. Whether leading/trailing whitespace is allowed (usually reject for identifiers).

Do not arbitrarily lowercase, trim, URL-decode, or Unicode-normalize claim values prior to matching unless specified by the protocol/contract. Two distinct identifiers must never collapse into one merely because the processing layer normalizes data on its own.

### 2.2. NumericDate: exp, nbf, and iat

**NumericDate** is a JSON number representing seconds since the Unix epoch (1970-01-01T00:00:00Z), as defined in RFC 7519. Values may be integers or include fractional parts; systems should agree on accepted precision.

~~~json
{
  "iat": 1794800000,
  "nbf": 1794800000,
  "exp": 1794800600
}
~~~

These values only illustrate NumericDate format. The unit is **seconds**, not milliseconds.

| Claim | Temporal condition | Behavior when invalid |
|---|---|---|
| **exp** | Current time must be strictly less than exp | Reject if current time is equal to or after exp |
| **nbf** | Current time must be equal to or after nbf | Reject if current time is still before nbf |
| **iat** | Must not be in the future beyond tolerance; token age within contract limit if configured | Reject when issued unreasonably in the future or token is too old per policy |

**exp** sets the final acceptance deadline. **iat** does not replace **exp**: knowing when a token was issued does not by itself tell you whether the token is still valid. If a system requires a maximum token age, it must be computed from **iat** and specified separately.

#### Avoiding Seconds vs. Milliseconds Mistakes

~~~json
{
  "exp": 1794800600
}
~~~

This is an example of NumericDate in seconds. If an issuer sends a millisecond timestamp (e.g., a 13-digit number) while the recipient interprets it as seconds, the token may be treated as valid for an extraordinarily long period. Both sides must agree on the unit; the recipient should enforce reasonable bounds on lifetime and timestamp values to detect unit mismatches.

#### Validity Time Bounds

Contracts should define:

- **Maximum lifetime:** e.g., an access token cannot live longer than a policy-defined duration.
- **Clock skew/leeway:** small, bounded clock tolerance; never use large leeway to compensate for broken system clocks.
- **Maximum age by iat:** when needing to reject tokens issued too far in the past.
- **Relationships between timestamps:** typically require **iat ≤ exp**; if **nbf** is present, check that it does not conflict with expiration or issuance policy.
- **Extreme values:** reject negative numbers, numbers outside the system's supported time range, or values exceeding application bounds.

Leeway is a verifier policy; it does not alter the NumericDate value inside the token. For example, a 30-second leeway is merely an illustration, not a mandatory number for every system.

### 2.3. Audience: String or Array of Strings

**aud** can be:

~~~json
{ "aud": "https://api.orders.example.com" }
~~~

or:

~~~json
{
  "aud": [
    "https://api.orders.example.com",
    "https://api.reports.example.com"
  ]
}
~~~

Recipients must support the exact forms permitted by the contract and verify their own audience using exact matching. Reject **aud** if it is a number, boolean, object, empty array, or array containing non-string elements. A contract may require a single audience to narrow usage scope.

### 2.4. Booleans, Objects, and Arrays in Extended Claims

Custom claims may use other JSON types if clearly defined by the contract:

~~~json
{
  "email_verified": true,
  "cnf": {
    "jkt": "base64url-thumbprint"
  },
  "permissions": [
    "orders:read",
    "orders:create"
  ]
}
~~~

The example above only illustrates data types; **cnf** follows the structure and semantics of token-binding profiles, while **email_verified** and **permissions** must be specified per the protocol/application in use.

Do not accept a claim with multiple interchangeable types—such as boolean `true`, string `"true"`, number `1`, and string `"1"`—carrying the same meaning. Enforcing **one canonical type** ensures consistent interpretation across parties and avoids comparison bugs.

## 3. Extended Claims, Claim Names, and Namespaces

### 3.1. Registered, Public, and Private Claim Names

RFC 7519 describes three groups of claim names:

- **Registered Claim Names:** names registered in the IANA JWT Claims Registry, such as **iss**, **sub**, **aud**, **exp**.
- **Public Claim Names:** names used publicly that must avoid collisions; they can be registered or use collision-resistant names, such as names based on an organization-controlled URI.
- **Private Claim Names:** names agreed privately between parties; prone to colliding with claims used by others.

Example of private/namespaced claim names:

~~~json
{
  "https://claims.example.com/tenant_id": "tenant-42",
  "https://claims.example.com/token_use": "access"
}
~~~

The URI name in the example is a way to create a collision-resistant namespace; it does not mean the recipient must dereference that URI. If using short names like **role**, **type**, **user**, or **scope_custom**, control collisions and define a single authoritative source.

### 3.2. Defining Schemas for Custom Claims

Each custom claim should have a minimum specification:

| Schema attribute | Question to answer |
|---|---|
| Claim name | Exact name; is it case-sensitive? |
| JSON type | String, number, boolean, object, or array? |
| Required? | Mandatory for which token profiles/receiving endpoints? |
| Value domain | Enum, format pattern, or numeric bounds? |
| Size | Maximum string length, array element count, object nesting depth? |
| Security meaning | Does the claim participate in authentication, authorization, or token-binding decisions? |
| Compatibility rules | When new values are added, how will older recipients handle them? |

Conceptual schema example:

~~~yaml
claims:
  token_use:
    type: string
    required: true
    allowed_values: ["access"]
    max_length: 16
  tenant_id:
    type: string
    required: true
    min_length: 1
    max_length: 64
  permissions:
    type: array
    required: false
    item_type: string
    max_items: 32
~~~

This is a design example, not a standard JWT schema. For an API, declare only the claims actually needed; do not put user profile data or sensitive information into a token if the recipient does not need it.

### 3.3. Unrecognized Claims

There is no universal rule forcing every recipient to reject every unknown claim. Handling depends on the profile:

- Extended claims unrelated to recipient decisions may be ignored if the contract permits.
- Required claims that are missing, wrongly typed, or out of domain must cause token rejection.
- Claims on which security policy depends must be understood and checked; never silently ignore them when parsing fails.
- Never interpret an unknown claim as a new privilege or automatically grant permissions based on similar-looking names.

This differs from the JOSE **crit** header: an extension marked critical that the recipient does not understand must be rejected per JOSE rules. Payload claims and critical headers serve different roles.

## 4. Value and Size Limits

JWTs travel over the network and are often parsed across multiple components. Without limits on size, depth, and value domains, tokens can cause memory/CPU pressure or interpretation discrepancies across systems.

### 4.1. Per-Claim Bounds

Contracts should define concrete limits rather than merely saying “valid values”:

| Claim / data | Limits to specify | Policy example |
|---|---|---|
| **iss** | Allowed value set, max length | Matches a configured issuer URI |
| **sub** | Length, format, uniqueness within issuer scope | Non-empty identifier string, max length per schema |
| **aud** | Max audience count, each element is a string, allowed values | Only audiences registered for the contract |
| **exp / nbf / iat** | Numeric type, time range, max lifetime, tolerance | NumericDate in seconds and within allowed horizon |
| **jti** | Length, entropy/uniqueness, replay storage duration | Identifier string per issuance rules |
| **scope** | Type, syntax, scope count and length | Space-delimited string per OAuth |
| **permissions / roles** | Element count, element type, value set | Only registered permissions |
| Object claims | Field count, nesting depth, total size | Reject overly deep or unnecessary nested objects |

Concrete numbers must derive from the actual protocol and system. For instance, limiting `aud` to at most 5 elements or `permissions` to at most 32 elements are illustrative choices, not limits set by RFC 7519.

### 4.2. Overall Token Size Limits

In addition to per-claim bounds, specify:

- Maximum byte size of the compact JWT string received via headers/requests.
- Maximum size of the decoded header, payload, and ciphertext.
- Maximum number of claims and object/array nesting depth.
- Maximum element count in arrays and individual string lengths.
- Timeouts/limits for parsing, signature verification, decryption, and replay-state lookups.

JWT does not impose one universal size limit suited to every application. Limits must be compatible with transport, proxies, gateways, cookies/headers, and downstream services. Tokens exceeding thresholds should be rejected early with controlled responses.

### 4.3. Caution Regarding Sensitive and Redundant Data

JWS payloads are Base64url-encoded, not confidentially encrypted. Avoid placing passwords, secrets, payment data, or unnecessary sensitive details in claims. Even with JWE, size limits still apply and decryption must occur only at authorized recipients; encryption does not eliminate replay or purpose-misuse risks.

Larger tokens increase bandwidth, parsing overhead, and truncation risk across intermediaries. Prefer minimal claims with stable semantics sufficient for recipient validation.

## 5. JSON Structure Checks and Consistent Parsing

### 5.1. Payload Must Be a JSON Object

Per RFC 7519, a JWT Claims Set is a JSON object. Recipients must reject non-object payloads, malformed JSON, or values violating profile rules.

Invalid Claims Set example:

~~~json
[
  "user-42",
  "orders:read"
]
~~~

Structurally valid JSON object example, though not necessarily contract-valid:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": "https://api.orders.example.com",
  "exp": 1794800600
}
~~~

The second example still needs signature, issuer, audience, time, token profile, and authorization verification.

### 5.2. Duplicate Claim Names

JSON parsers may behave differently when an object contains repeated property names. RFC 7519 requires claim names in a Claims Set to be unique; parsers may reject duplicate names or apply the last-member-wins rule as described in the RFC.

To prevent two components from interpreting a token differently, contracts should require **rejecting JSON with duplicate claim names**. The following example must be rejected under this policy:

~~~json
{
  "aud": "https://api.orders.example.com",
  "aud": "https://api.inventory.example.com"
}
~~~

If one layer picks the first value and another picks the last, audience decisions could diverge between gateway and API. Never allow duplicate keys to create ambiguity.

### 5.3. Data Types Must Be Strictly Checked

The following examples are not equivalent:

~~~json
{
  "exp": 1794800600,
  "email_verified": true,
  "permissions": ["orders:read"]
}
~~~

~~~json
{
  "exp": "1794800600",
  "email_verified": "true",
  "permissions": "orders:read"
}
~~~

The second example turns a number into a string, a boolean into a string, and an array into a string. Never coerce types to “rescue” a token. Type coercion can cause two systems to evaluate the same token differently.

### 5.4. Parsers and Untrusted Input Handling

- Use vetted JSON parsers and JOSE libraries; avoid rolling custom parse/verify logic.
- Bound input length before decoding/parsing and bound structural depth.
- Reject malformed JSON, wrong types, out-of-range numbers, and unsupported data.
- Never use unverified claims to construct arbitrary URLs, fetch resources, or query key sources.
- After cryptographic verification, continue validating schema and policy; a signature does not substitute for content validation.
- If a token is parsed by multiple gateways/services, align parser policies and duplicate-member rules.

## 6. Example Claim Contract for an Access Token

The example below illustrates a contract for an orders API. This is a conceptual schema, not a library standard schema:

~~~yaml
contract_id: orders-access-v1
token_profile: oauth2-jwt-access-rfc9068
required_claims:
  iss:
    type: string
    allowed_values:
      - "https://id.example.com"
  sub:
    type: string
    min_length: 1
    max_length: 128
  aud:
    type: string_or_array_of_strings
    must_contain: "https://api.orders.example.com"
    max_audiences: 2
  exp:
    type: numeric_date_seconds
    required: true
    max_lifetime_seconds: 600
  iat:
    type: numeric_date_seconds
    required: true
    max_age_seconds: 600
  jti:
    type: string
    required: true
    max_length: 128
  client_id:
    type: string
    required: true
    allowed_values:
      - "storefront-web"
  scope:
    type: string
    required: true
    syntax: oauth_space_delimited
    max_length: 512
custom_claims:
  tenant_id:
    type: string
    required: true
    min_length: 1
    max_length: 64
  permissions:
    type: array_of_strings
    required: false
    max_items: 32
limits:
  compact_token_max_bytes: 8192
  json_nesting_depth: 8
  duplicate_claim_names: reject
~~~

The numeric limits in this example are **illustrative application choices**. They must be tuned to architecture, profile, and operational needs. For RFC 9068, all profile claims and rules must be satisfied in full; the example schema does not replace reading the standard.

Illustrative payload:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": "https://api.orders.example.com",
  "client_id": "storefront-web",
  "iat": 1794800000,
  "exp": 1794800600,
  "jti": "at-7f19a2",
  "scope": "orders:read orders:create",
  "tenant_id": "tenant-42",
  "permissions": ["orders:read"]
}
~~~

This payload only illustrates claims and data types; it is **not a signed JWT** and is insufficient to grant authorization. The API must still verify signature, issuer, audience, token type, timestamps, scopes, and access permissions on the specific order object.

## 7. Claims Validation Workflow

~~~mermaid
flowchart TD
    A[Receive JWT] --> B[Check structure and size limits]
    B --> C{Payload is a valid JSON object?}
    C -->|No| X[Reject]
    C -->|Yes| D{Duplicate claim names?}
    D -->|Yes| X
    D -->|No| E[Verify signature or decrypt per contract]
    E --> F{Cryptographic protection valid?}
    F -->|No| X
    F -->|Yes| G{All required claims present?}
    G -->|No| X
    G -->|Yes| H{Correct types and value domains?}
    H -->|No| X
    H -->|Yes| I{Timestamps and audience valid?}
    I -->|No| X
    I -->|Yes| J{Scope and resource permissions valid?}
    J -->|No| X
    J -->|Yes| K[Accept for corresponding operation]
~~~

Conceptual pseudocode:

~~~text
validateClaims(claims, contract, operation, now):
    reject if claims is not a JSON object
    reject if duplicate claim names exist
    reject if size/depth/claim count exceeds limits

    for each required claim in contract:
        reject if claim is missing
        reject if JSON type violates schema
        reject if value is empty or outside allowed domain

    validate iss and aud per contract
    validate exp, nbf, iat, and age/lifetime limits
    validate custom claims such as purpose, tenant_id per profile
    validate scope/permissions for operation
    validate access permission on specific resource
    ACCEPT only when all conditions pass
~~~

The complete flow must verify signature/decryption per contract before trusting claims. Size, structure, and JSON syntax checks may happen earlier for early rejection, but unverified claims must never be used to grant permissions or trigger side effects.

## 8. Common Mistakes and Expected Outcomes

| Scenario | Design flaw | Correct outcome |
|---|---|---|
| Missing **exp** in a profile requiring exp | Allowing tokens without an expiration deadline | Reject |
| **exp** is string `"1794800600"` | Auto-coercing string to number | Reject due to wrong type |
| **exp** uses milliseconds | Misinterpreting time unit | Reject via range/lifetime bounds check |
| **aud** is an object or array containing numbers | Checking only claim existence | Reject due to wrong type |
| Empty **sub** | Using an invalid identifier | Reject |
| **iat** too far in the future | Not validating issuance timestamp | Reject |
| **exp** in the past | Verifying signature only | Reject as expired |
| **nbf** in the future | Ignoring not-before timestamp | Reject until effective |
| **scope** is an array in a profile requiring a string | Data type coercion | Reject |
| Missing **client_id** in RFC 9068 | Applying generic JWT rules instead of profile rules | Reject |
| Claim **tenant_id** has wrong type | Trusting custom claims without schema | Reject |
| Two claims share the same name with different values | Different layer parsers pick different values | Reject per duplicate-claim policy |
| Token payload too large | No size bounds | Reject before excessive resource consumption |
| Unknown claim present when profile allows ignoring | Rejecting all unrecognized claims without justification | Handle per profile policy; do not grant permissions from unknown claim |

## 9. Claims Contract Completion Checklist

**Completeness**

- [ ] Token profile and mandatory claim set clearly defined for each receiving endpoint.
- [ ] RFC 7519 registered claims distinguished from profile-mandatory claims like RFC 9068 or OIDC.
- [ ] Missing mandatory claims are never backfilled with defaults.

**Types and Values**

- [ ] Every claim has an exact JSON type and explicit value domain.
- [ ] **iss**, **sub**, **aud**, **jti**, **client_id**, and **scope** are validated per semantics and profile.
- [ ] **exp**, **nbf**, and **iat** use NumericDate in seconds and are checked for range, ordering, and lifetime.
- [ ] Limits enforced on string lengths, array item counts, object depth, and total claim count.
- [ ] No implicit type coercion, trimming, or identifier normalization outside defined rules.

**Parsers and Bounds**

- [ ] Payload must be a valid JSON object.
- [ ] Duplicate claim names are handled consistently; rejection preferred.
- [ ] Compact token size, decoded payload size, and parse/verify time are bounded.
- [ ] Unverified claims are never used to authorize or trigger side effects.

**Operations**

- [ ] Issuers and recipients share the same contract schema/version.
- [ ] Tests exist for missing claims, wrong types, out-of-range values, wrong time units, and oversized tokens.
- [ ] Compatibility policy exists when adding claims or new enum values.
- [ ] Unnecessary sensitive data is kept out of JWTs.

**Key takeaway:** A valid claim must be **present when required, of the exact expected type, within allowed value bounds, and faithful to its meaning in the token profile**. A valid signature does not turn schema-invalid data into trustworthy data.

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): Claims Set, registered claim names, NumericDate, and claim-name processing rules.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and key fields.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT verification practices and preventing confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): Mandatory claims and rules for JWT access tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token claims and validation rules.
- [IANA JSON Web Token Claims Registry](https://www.iana.org/assignments/jwt/jwt.xhtml): Registry of registered claim names.
