# Missing or Mismatched iss, aud, typ, or Required Claims

> **Chapter:** Security Testing  
> **Scope:** Security – JSON Web Token (JWT), part of module SECURITY_TOKEN_SECURITY_JWT. This article focuses on testing verification conditions for issuer, audience, token type, and required claims across JWT profiles; applicable independently of programming language and framework.

## 1. Why Test Claims and Token Profiles?

A JWT can be structurally valid, carry a valid signature, and still be unsuitable for the API receiving it.

For example, the Billing API receives a token:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-123",
  "aud": "inventory-api",
  "scope": "invoice:read",
  "exp": 1800000300
}
~~~

The token may be validly signed by the issuer and not yet expired. However:

- **iss** might not be an issuer trusted by the Billing API.
- **aud** is intended for the Inventory API, not the Billing API.
- The token might belong to another type, such as an ID Token rather than an access token.
- A claim required by the Billing API's profile might be missing.
- A claim might be present yet have the wrong data type or wrong value.

If the API checks only the signature and expiration, the token may be accepted in the wrong context. This leads to cross-JWT confusion, token substitution, or accepting a credential belonging to another system/application.

**The objective of testing** is to prove that a token is accepted only when it simultaneously satisfies:

1. Verification using an approved algorithm and trusted key.
2. Issuance by an appropriate issuer.
3. Targeting of the right resource server.
4. Matching of the right token type/profile.
5. Presence of all required claims with valid data types and values.
6. Satisfaction of temporal conditions and additional profile policies.

You cannot infer that a JWT is valid merely from successfully decoding its payload. Claims are only trustworthy after completing cryptographic verification and profile-specific validation checks.

## 2. Distinguishing General JWT Rules from Profile Rules

A common misconception is assuming every registered JWT claim must appear in every token.

RFC 7519 defines a common set of claims and their meanings, but does not mandate that every JWT contain **iss**, **aud**, **sub**, **exp**, or other claims. Which claims must be present for a token to be valid depends on the application context and the JWT profile in use.

Therefore, before writing tests, establish a **validation contract** that explicitly defines:

- Which profile is under test.
- Which claims are required and which are optional.
- The data type of each claim.
- Accepted values or value sets.
- Comparison and normalization rules.
- Temporal and clock-skew conditions.
- Required header parameters.
- Rules distinguishing this profile from other JWT types.

For example, under RFC 9068, the JWT access token profile requires the claims **iss**, **exp**, **aud**, **sub**, **client_id**, **iat**, and **jti**. This profile also requires **typ** in the JOSE header to indicate it is a JWT access token. Those requirements do not imply every RFC 7519 JWT must carry all of these fields.

| Context | Rule |
|---|---|
| Custom internal JWT | The application must explicitly declare required claims and validation conditions. |
| JWT access token per RFC 9068 | Has a dedicated set of required claims and requires **typ** in the JOSE header. |
| OpenID Connect ID Token | Must comply with OpenID Connect Core claim and validation requirements. |
| Security Event Token or specialized JWT | Apply its corresponding profile rather than mechanically reusing access-token rules. |

### 2.1. Creating a Profile Manifest Before Testing

Sample manifest:

~~~yaml
profile: billing-api-access-token
expected_issuer: https://identity.example.test
expected_audience: https://billing.example.test
accepted_typ:
  - at+jwt
  - application/at+jwt
required_claims:
  iss:
    type: string
  aud:
    type: string-or-array-of-strings
  sub:
    type: string
  exp:
    type: numeric-date
  iat:
    type: numeric-date
  jti:
    type: string
  client_id:
    type: string
optional_claims:
  - scope
  - tenant_id
  - authz_ver
~~~

This is an illustrative manifest for a specific access token profile. Actual claim sets and values must come from the system's token issuance/consumption contract.

A manifest gives tests unambiguous criteria. Without defining the profile, a test team might falsely flag an optional claim as an error or overlook a required claim.

## 3. Verification Workflow to Test

A verification pipeline can be modeled as follows:

~~~mermaid
flowchart TD
    A["Receive JWT"] --> B["Parse structure and header in untrusted state"]
    B --> C["Select issuer/key config from trust allowlist"]
    C --> D["Validate algorithm and verify signature"]
    D -->|Fail| X["Reject: invalid_token"]
    D -->|Pass| E["Verify issuer and token profile"]
    E -->|Fail| X
    E --> F["Check required claims and data types"]
    F -->|Fail| X
    F --> G["Check audience and timestamps"]
    G -->|Fail| X
    G --> H["Create verified principal"]
    H --> I["Proceed to authorization"]
~~~

Points to note:

- Header and payload may be pre-parsed for routing or preparation, but that data remains untrusted.
- Never use an unverified **iss** to automatically fetch metadata or keys from an arbitrary URL supplied by the token.
- Select issuers/keys only from managed configurations or trust lists.
- **typ** resides in the JOSE header, protected by the JWS signature; rely on its value only after verifying the token.
- Create a principal or perform authorization only after all mandatory verification conditions succeed.

Internal ordering may vary by library and architecture. What matters is never letting unverified claims serve as a trust anchor, and never skipping a verification step.

## 4. Testing iss – Missing or Mismatched Issuer

### 4.1. Role of iss

The **iss** claim identifies the principal that issued the JWT. The resource server needs to know which issuers are trusted and whether the token under verification was genuinely issued by that issuer.

Example:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-123",
  "aud": "billing-api",
  "exp": 1800000300
}
~~~

**iss** is a registered claim, though RFC 7519 does not require every JWT to include it. If the profile requires an issuer, tokens missing **iss** must be rejected.

### 4.2. Negative Cases to Test

| Test Case | iss Value | Expected Outcome When Profile Requires Specific Issuer |
|---|---|---|
| ISS-01 | Claim missing | Reject. |
| ISS-02 | null | Reject due to wrong data type. |
| ISS-03 | Empty string | Reject as not a valid issuer per profile. |
| ISS-04 | Number or boolean | Reject. |
| ISS-05 | Different issuer | Reject. |
| ISS-06 | Right issuer with different letter case | Reject if not equal to configured value per comparison rules. |
| ISS-07 | Issuer with differing trailing `/` from config | Reject if the two identifiers are unequal. |
| ISS-08 | Issuer using a different scheme, e.g. HTTP instead of HTTPS | Reject. |
| ISS-09 | Issuer with different port or path | Reject. |
| ISS-10 | Issuer not in trust allowlist | Reject. |

Per RFC 7519, the **iss** value is a case-sensitive StringOrURI. StringOrURI values are compared as exact strings without automatic transformation or canonicalization. If a system chooses to use a custom canonicalization rule, that rule must be explicitly defined and applied consistently on both issuer and verifier sides.

For example, do not assume these two values are equal unless the configuration specifies so:

~~~text
https://identity.example.test
https://identity.example.test/
~~~

Also never use loose comparisons such as:

~~~text
issuer.endsWith("example.test")
issuer.contains("identity")
issuer.startsWith("https://identity")
~~~

Loose comparisons can allow spoofed issuers or issuers outside the trust boundary to pass.

### 4.3. Testing Multiple Issuers

If a resource server accepts multiple issuers, each issuer must have its own trust configuration:

| Issuer | Key Set | Valid Audience | Profile |
|---|---|---|---|
| Identity A | JWKS A | billing-api | access-token-v1 |
| Identity B | JWKS B | partner-billing | partner-access-v1 |

Important tests:

- Token from issuer A signed with key A and having **iss** A: accept if remaining conditions are valid.
- Token from issuer A yet declaring **iss** B: reject.
- Token declaring issuer A yet signed with a key not belonging to issuer A: reject.
- Token from an issuer not in the allowlist: reject.
- Issuer A removed from trust config: new tokens from A must be rejected once the change takes effect.
- Key rotation for issuer A must not cause the resource server to inadvertently accept another issuer.

Never use **jku**, **x5u**, or arbitrary URLs inside the token to discover issuer keys. Key discovery must go through trusted configuration and metadata.

### 4.4. Distinguishing Issuer Errors from Signature Errors

If a test creates a token with the wrong **iss** while also signing it with an untrusted key, the validator may reject at signature verification. That test does not prove the issuer check works.

To isolate issuer testing:

1. Use a valid test key belonging to the expected issuer.
2. Create a validly signed JWT.
3. Change **iss** to another issuer.
4. Send the token to the validator of the profile under test.
5. Verify the token is rejected due to issuer mismatch.

A separate test verifies cases where the signature was not created by a trusted issuer's key.

## 5. Testing aud – Missing or Mismatched Audience

### 5.1. Role of aud

The **aud** claim identifies the recipients or resource servers that the JWT is intended for. Each principal processing the token must identify itself with a value in the audience.

RFC 7519 permits:

- A single audience represented as a string.
- Multiple audiences represented as an array of strings.

If the **aud** claim is present yet the resource server does not find its identifier in it, the JWT must be rejected. If the profile requires **aud**, a missing claim must also be rejected.

### 5.2. Negative Cases to Test

Suppose the Billing API expects audience:

~~~text
https://billing.example.test
~~~

| Test Case | aud Value | Expected Outcome |
|---|---|---|
| AUD-01 | Claim missing | Reject if required by profile. |
| AUD-02 | null | Reject. |
| AUD-03 | Empty string | Reject. |
| AUD-04 | Number or boolean | Reject due to wrong type. |
| AUD-05 | JSON object | Reject. |
| AUD-06 | Empty array | Reject per profile. |
| AUD-07 | A different audience | Reject. |
| AUD-08 | Array containing only other audiences | Reject. |
| AUD-09 | Array containing Billing API and another audience | Handle per multi-audience policy. |
| AUD-10 | Similar string differing only in path | Reject. |
| AUD-11 | String containing only service name such as billing | Reject if not the configured identifier. |
| AUD-12 | Audience with different letter case | Reject if not equal to identifier per comparison rules. |
| AUD-13 | Array containing non-string elements | Reject. |
| AUD-14 | Array with duplicate elements | Handle per profile rules; flag non-standard structure if required. |

### 5.3. Exact Identifier Testing

Do not use substring checks:

~~~text
expected_audience in token.aud_text
~~~

For instance, if the Billing API expects:

~~~text
https://billing.example.test
~~~

the following values must not be automatically accepted:

~~~text
https://billing.example.test.attacker.invalid
https://billing.example.test/admin
https://other.example.test/billing
billing
~~~

Audience must be matched against the exact configured identifier and profile rules. Never arbitrarily strip paths, ports, or schemes during comparison.

### 5.4. Testing Array Audiences

Example token:

~~~json
{
  "aud": [
    "https://billing.example.test",
    "https://reporting.example.test"
  ]
}
~~~

The Billing API may accept the token if the profile permits multiple audiences and its identifier is present in the array.

However, if policy requires tokens to target only a single resource server, multi-audience arrays must be rejected. This is a profile/policy requirement, not a universal rule for all JWTs.

Tests must verify both layers:

- Does the resource server appear exactly in **aud**?
- Does the count and set of audiences comply with policy?

RFC 9068 requires the resource server to verify that **aud** contains its corresponding resource indicator. Do not accept a token merely because it was signed by the same issuer.

### 5.5. Testing Cross-Resource Token Substitution

Create two validly signed tokens:

~~~json
{
  "iss": "https://identity.example.test",
  "aud": "inventory-api",
  "sub": "user-123",
  "exp": 1800000300
}
~~~

and:

~~~json
{
  "iss": "https://identity.example.test",
  "aud": "billing-api",
  "sub": "user-123",
  "exp": 1800000300
}
~~~

Expected outcomes:

- Inventory API accepts the Inventory-audience token if other conditions pass.
- Billing API rejects the token intended solely for Inventory.
- Inventory API rejects the token intended solely for Billing.
- No service skips audience validation because the issuer is the same.

This is a critical test for catching access tokens reused at the wrong resource server.

## 6. Testing typ – Missing or Wrong Token Type

### 6.1. typ Is a Header Parameter, Not a Claim

**typ** resides in the JOSE header:

~~~json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "key-2026-01"
}
~~~

It is not inside the JWT Claims Set. Do not confuse:

- JOSE header **typ**: describes the JWT content media type.
- Payload claim named **typ**: a separate application/profile-defined claim if used.
- OAuth response **token_type**: describes how the client uses the access token, e.g. Bearer.

These three values are not interchangeable.

### 6.2. typ Is Not Mandatory for Every JWT

RFC 7519 defines **typ** as an optional header parameter. RFC 8725 recommends explicit typing for new JWT applications and recommends mutually exclusive validation rules across distinct JWT types.

Therefore, tests must follow the profile:

- Generic JWTs not requiring **typ**: do not automatically flag missing **typ** as an error.
- JWT access tokens per RFC 9068: must verify **typ** is **at+jwt** or **application/at+jwt**.
- Custom profiles with custom token types: verify exact declared values.

### 6.3. Test Matrix for typ

Assume the API uses RFC 9068:

| Test Case | JOSE Header | Expected Outcome |
|---|---|---|
| TYP-01 | Missing **typ** | Reject. |
| TYP-02 | **typ** is null | Reject. |
| TYP-03 | **typ** is number or object | Reject. |
| TYP-04 | **typ** is JWT | Reject per access token profile. |
| TYP-05 | **typ** is application/jwt | Reject per access token profile. |
| TYP-06 | **typ** is at+jwt | Accept if other conditions are valid. |
| TYP-07 | **typ** is application/at+jwt | Accept if other conditions are valid. |
| TYP-08 | **typ** is an unrelated media type | Reject. |
| TYP-09 | **typ** only resembles at+jwt | Reject. |
| TYP-10 | **typ** is right yet signature is wrong | Reject. |

Media type names and subtypes are case-insensitive per media type rules. When testing **typ**, apply exact media type comparison rules and profile-accepted values; never broaden to approximate, prefix, or substring matching.

### 6.4. Preventing ID Tokens from Being Mistaken for Access Tokens

ID Tokens and JWT access tokens may share similar structure, the same issuer, or the same signing key. If a resource server checks only signature, **iss**, **sub**, and **exp**, an ID Token might be mistakenly accepted as an access token.

Under the RFC 9068 profile:

- Access tokens must carry the appropriate **typ**.
- **aud** must target the resource server.
- Required claims must be complete.
- Validation rules must distinguish access tokens from ID Tokens.

Key test:

1. Create a valid OpenID Connect ID Token.
2. Send the ID Token to an endpoint requiring an access token.
3. Verify the resource server rejects it.
4. Confirm the rejection comes from profile/type/audience validation, not merely a malformed token.
5. Send a valid access token to the same endpoint and verify acceptance.

Do not rely on a single indicator when the profile provides multiple distinguishing conditions. RFC 8725 requires validation rules for different JWT types to be mutually exclusive.

## 7. Testing Missing Required Claims

### 7.1. Required Claims Depend on the Profile

A claim becomes mandatory only when the profile or application defines it as required.

For example, under the RFC 9068 JWT access token profile:

| Claim | RFC 9068 Requirement |
|---|---|
| **iss** | Required |
| **exp** | Required |
| **aud** | Required |
| **sub** | Required |
| **client_id** | Required |
| **iat** | Required |
| **jti** | Required |
| **scope** | Not mandatory in every token; depends on authorization request and profile |
| **typ** | Required profile header parameter, not a payload claim |

For another profile, the required claim set may differ. Do not copy RFC 9068's list to a custom JWT without an explicit design decision.

### 7.2. Testing Each Missing Claim Individually

Create a valid baseline token, then remove one claim at a time:

| Test Case | Removed Claim | Expected Outcome if Claim Is Required |
|---|---|---|
| REQ-01 | **iss** | Reject. |
| REQ-02 | **aud** | Reject. |
| REQ-03 | **sub** | Reject. |
| REQ-04 | **exp** | Reject. |
| REQ-05 | **iat** | Reject. |
| REQ-06 | **jti** | Reject. |
| REQ-07 | **client_id** | Reject. |
| REQ-08 | Custom claim required by profile | Reject. |
| REQ-09 | Optional claim | Accept if no other rule requires it. |

Key rule: remove only one claim per test. If **iss**, **aud**, and **sub** are removed simultaneously, the validator may reject at an early step and the test fails to prove each individual condition.

### 7.3. Distinguishing Missing, Null, Empty, and Wrong Type

These cases are distinct and should have separate tests:

~~~json
{}
~~~

~~~json
{
  "sub": null
}
~~~

~~~json
{
  "sub": ""
}
~~~

~~~json
{
  "sub": 123
}
~~~

If **sub** is a required string:

- Missing: claim is absent.
- Null: key exists with JSON null value, not a string.
- Empty: is a string but may violate semantic rules.
- Number: wrong data type.

Do not check merely containsKey("sub"). Validate data type and content constraints per profile.

## 8. Testing Claims Present with Wrong Type or Wrong Value

### 8.1. Data Type Checks

A profile must specify claim data types. Examples:

| Claim | Typical Type per Standard/Profile | Invalid Examples |
|---|---|---|
| **iss** | StringOrURI | 123, true, object |
| **aud** | String or array of strings | Number, object, array containing numbers |
| **sub** | StringOrURI | Number, array |
| **exp** | NumericDate | "1800000300" as string, boolean |
| **nbf** | NumericDate if present | String or object |
| **iat** | NumericDate | "yesterday" |
| **jti** | String | Array or object |
| **client_id** | String | Number or null |
| **scope** | String per common OAuth profiles | Object or array if profile forbids |
| **roles** | Per profile schema | String if profile requires array |

Never infer data types from claim names alone. Rely on the RFC or actual profile contract.

### 8.2. Semantic Constraint Checks

A value can have the right type yet remain semantically invalid:

- **iss** is a string but not a trusted issuer.
- **aud** is a string array but does not contain the current resource server.
- **sub** is an empty string or outside the accepted namespace.
- **exp** is a NumericDate but already expired.
- **iat** is a NumericDate but further in the future than permitted.
- **jti** is a string but duplicated in a context requiring unique identifiers.
- **tenant_id** is properly formatted but the tenant does not exist or is outside the trust scope.
- **authz_ver** is a number but lower than the current version or outside the permitted range.

Distinguish schema errors from policy errors. A wrong type is a structural/validation error; a properly typed yet disallowed value is a profile or authorization-context failure.

### 8.3. Testing Custom Claims

Suppose a profile requires:

~~~json
{
  "tenant_id": "tenant-42",
  "authz_ver": 7,
  "roles": [
    "invoice-reader"
  ]
}
~~~

Tests should cover:

- **tenant_id** missing.
- **tenant_id** is null or empty string.
- **tenant_id** wrong format.
- **tenant_id** belongs to a disallowed tenant.
- **authz_ver** missing.
- **authz_ver** is negative or wrong type.
- **roles** is a string instead of an array.
- **roles** contains non-string elements.
- Role not in the profile's vocabulary.
- Structurally valid claim inconsistent with the subject's current state.

If a custom claim is optional, test a token without that claim to confirm the system still behaves as designed.

## 9. Testing Temporal Claims Within the Required Claims Set

**exp**, **nbf**, and **iat** are frequent sources of bugs when testing missing or wrongly typed claims.

### 9.1. exp

If the profile requires **exp**:

- Missing: reject.
- Null: reject.
- String instead of NumericDate: reject.
- Expired token: reject.
- Unexpired token: accept if other conditions pass.
- Token expiring right at the boundary: check time rules and configured leeway.

Current time must be strictly before **exp**. Clock-skew leeway, if used, must be small and explicitly defined. Never let components use inconsistent leeway values.

### 9.2. nbf

If the profile requires **nbf**, test:

- Missing.
- Null.
- Wrong NumericDate type.
- **nbf** in the future.
- **nbf** in the past.
- Boundary **nbf** equal to current time.
- Token with clock skew within allowance and exceeding allowance.

If **nbf** is optional, omitting it is not automatically an error.

### 9.3. iat

If the profile requires **iat**, test:

- Missing or null.
- String instead of NumericDate.
- Future value exceeding allowance.
- Value too old if the profile enforces a maximum token age.
- **iat** greater than **exp**.
- Issuance time inconsistent with credential issuance rules.

RFC 7519 defines **iat** as the issuance time; applying a maximum age limit or cross-claim correlation rules is a profile policy.

## 10. Testing Duplicate Claims and Unusual JSON

A JWT Claims Set is a JSON object. Claim names within a Claims Set must be unique. RFC 7519 requires parsers to reject JWTs with duplicate claim names or use a parser that returns only the lexically last duplicate member per the standard's rules.

Example payload to avoid:

~~~json
{
  "iss": "https://identity.example.test",
  "aud": "billing-api",
  "aud": "inventory-api",
  "sub": "user-123",
  "exp": 1800000300
}
~~~

If components parse JSON differently, one side might observe the first **aud** while the other observes the last **aud**. This causes divergent verification decisions.

Tests should cover:

- Duplicate **iss**.
- Duplicate **aud**.
- Duplicate **typ** in the JOSE header.
- Duplicate custom claims.
- Malformed JSON.
- Unusual Unicode or escaping in issuer/audience.
- JSON numbers exceeding parser numeric limits.
- Nested arrays or objects where the profile requires strings.

Standardize parsers and duplicate-member policies. In high-security environments, rejecting JSON with duplicate claim names prevents inconsistent behavior across components.

## 11. Testing Cross-JWT Confusion

Cross-JWT confusion occurs when a token issued for one purpose is accepted in a different context.

Examples:

- An ID Token sent to an API in place of an access token.
- A JWT intended for one service sent to another service.
- A staging JWT sent to production.
- A token with a valid issuer yet belonging to a different profile.
- A token intended for one authentication flow used as a credential in another flow.

RFC 8725 recommends that validation rules for different JWT types issued by the same issuer be mutually exclusive. Distinguishing mechanisms can combine:

- Explicit **typ**.
- Distinct required claims.
- Distinct claim values.
- Distinct header parameters.
- Distinct keys.
- Distinct audiences.
- Distinct issuers.

### 11.1. Cross-Profile Matrix

| Input Token | Expected Endpoint | Outcome |
|---|---|---|
| Access token profile A | Resource A | Accept if valid. |
| Access token profile A | Resource B | Reject on audience mismatch. |
| ID Token | Resource API | Reject per access-token profile. |
| Token signed by staging issuer | Production API | Reject. |
| Token with Security Event Token **typ** | API access token | Reject. |
| Token missing profile-distinguishing claim | Endpoint requiring specific profile | Reject. |
| Right issuer yet wrong required claim set | Endpoint of another profile | Reject. |

Do not rely on a single signal when profiles can be distinguished by multiple conditions. For example, right **typ** yet wrong audience must still be rejected.

## 12. Constructing Test Fixtures Properly

### 12.1. Using a Valid Baseline Token

Start with a token signed by a trusted test key that satisfies the full profile:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-123",
  "aud": "https://billing.example.test",
  "client_id": "billing-web",
  "iat": 1800000000,
  "exp": 1800000300,
  "jti": "test-token-001",
  "scope": "invoice:read"
}
~~~

JOSE header:

~~~json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "test-key-01"
}
~~~

This is an illustrative fixture modeled on RFC 9068. Timestamps should be generated relative to a fixed test clock so tests do not depend on wall time.

### 12.2. Re-sign Tokens When Testing Claims

This is the most important rule when testing claim validators.

If you modify the payload after signing without re-signing, the signature becomes invalid. The validator may reject at signature verification before touching **iss**, **aud**, or required claims.

To test claim validation:

1. Build a valid baseline token.
2. Modify exactly one claim or header parameter.
3. Re-sign with a test key trusted by the validator.
4. Send the token to the endpoint.
5. Verify the error corresponds to the condition under test.

Examples:

- Testing **aud** mismatch: create a validly signed token with a different audience.
- Testing missing **iss**: create a validly signed token whose payload omits **iss**.
- Testing wrong **typ**: create a validly signed token whose JOSE header carries another type.
- Testing missing **client_id**: re-sign the token after removing that claim.

Maintain separate tests for post-signing tampering to test signature verification. Never substitute signature failure tests for claim failure tests.

### 12.3. Fixing the Clock in Tests

Never use random timestamps or depend on real wall time across all tests. Use a mock/fixed clock to generate cases:

- Token still valid.
- Token just expired.
- Token before **nbf**.
- **iat** in the future.
- Token exceeding maximum age.
- Token right on the clock-skew boundary.

This keeps tests reproducible and non-flaky.

## 13. Pseudocode for Profile Validation Testing

The following pseudocode illustrates the validation steps. This is conceptual logic, not a specific library API.

~~~text
function validate_token_for_profile(token, profile):
    parsed = parse_compact_token(token)

    # Use only trusted issuer/key configuration.
    issuer_config = profile.trusted_issuers.lookup_candidate(parsed.untrusted_issuer)

    if issuer_config is null:
        reject("invalid_token")

    verify_allowed_algorithm(parsed.header.alg, issuer_config.allowed_algorithms)
    verify_signature(parsed, issuer_config.trusted_keys)

    # Only after signature verification trust claims/header.
    require_string(parsed.claims.iss)
    require_exact_issuer(parsed.claims.iss, profile.expected_issuer)

    require_accepted_typ(parsed.header.typ, profile.accepted_typ)

    for claim in profile.required_claims:
        require_present(parsed.claims, claim.name)
        require_type(parsed.claims[claim.name], claim.type)
        require_semantics(parsed.claims[claim.name], claim.constraints)

    require_audience_contains_expected(
        parsed.claims.aud,
        profile.expected_audience
    )

    validate_temporal_claims(parsed.claims, profile.clock_policy)

    return verified_principal(parsed.claims)
~~~

Check functions must handle missing claims, nulls, wrong types, and wrong values. Never let property access or automatic type coercion turn a malformed token into a valid one.

For multi-issuer setups, candidate lookup must be restricted to the trust configuration. Never fetch keys or discovery metadata from arbitrary issuers extracted from the token.

## 14. Testing HTTP Outcomes and External Behavior

An invalid token must be rejected consistently.

For OAuth Bearer access tokens, RFC 6750 defines the **invalid_token** error. Under RFC 9068, mandatory verification failures must also be handled as **invalid_token**.

| Case | Typical Expected Outcome |
|---|---|
| Invalid signature | HTTP 401, **invalid_token**. |
| Missing or wrong **iss** | HTTP 401, **invalid_token**. |
| Missing or wrong **aud** | HTTP 401, **invalid_token**. |
| **typ** incompatible with profile | HTTP 401, **invalid_token**. |
| Required claim missing or wrong type | HTTP 401, **invalid_token**. |
| Expired token | HTTP 401, **invalid_token**. |
| Valid token yet insufficient scope | HTTP 403, **insufficient_scope** per Bearer token usage if applicable. |
| Valid token yet principal unauthorized for object | Reject per authorization policy, typically 403 or 404 depending on API. |

Never leak internal details such as which issuers are trusted, which audience is configured, which internal claim name is missing, valid key IDs, token structures or sensitive claim values, or how closely a token matched the profile.

Internal logs may record reason codes such as:

~~~text
JWT_ISSUER_MISMATCH
JWT_AUDIENCE_MISMATCH
JWT_TYPE_MISMATCH
JWT_REQUIRED_CLAIM_MISSING
~~~

Logs must never contain raw JWTs.

### 14.1. Verifying Zero Side Effects

When a token is rejected, verify:

- No session or authenticated principal is created.
- No business logic executes.
- No sensitive data is queried beyond what validation requires.
- No background jobs or messages are emitted.
- No audit/business state is updated as if the request were valid.
- No invalid authentication result is cached as valid.
- No cached data from a previous request is returned.

## 15. Comprehensive Test Matrix

| Group | Representative Test Cases | Outcome |
|---|---|---|
| Issuer | Missing, null, wrong type, wrong URL, issuer outside allowlist | Reject |
| Issuer comparison | Wrong slash, path, scheme, port, or case per profile | Reject |
| Issuer-key binding | **iss** declares issuer A yet signature does not belong to key A | Reject |
| Audience | Missing, null, wrong type, audience for another resource | Reject |
| Audience array | Contains exact expected audience or only other audiences | Per policy; accept only when exact identifier and profile match |
| Audience matching | Prefix, substring, or near-match URL | Reject |
| Token type | Missing **typ** or wrong profile | Reject if required by profile |
| Token type confusion | ID Token sent to access-token endpoint | Reject |
| Required claims | Each required claim removed individually | Reject |
| Claim type | Number/string/object/array/null violating schema | Reject |
| Claim semantics | Empty value, wrong namespace, out of range, or no longer valid | Reject |
| Temporal | **exp**, **nbf**, **iat** missing/wrong/out-of-bounds | Per profile; reject on violation |
| Duplicate claims | **iss**, **aud**, or other claims appearing twice | Reject or handle per published parser policy |
| Cross-profile | Token from another issuer/profile/resource | Reject |
| Signature isolation | Invalid claim with valid signature | Reject at claim validation |
| Signature tampering | Payload modified after signing | Reject at signature validation |
| Error handling | Invalid token vs. insufficient scope | Properly distinguish 401 and 403 |
| Side effects | Invalid token sent to write endpoint | Zero side effects |

## 16. Automated Testing and Property-Based Testing

Beyond fixed test cases, automated tests can generate claim variants:

- Generate issuer strings resembling the valid issuer.
- Generate audience as string, array, empty array, and array with wrong-type elements.
- Generate null, empty, number, boolean, object, and nested array claim values.
- Generate combinations of missing required claims.
- Generate valid, invalid, and missing **typ**.
- Generate tokens of other profiles using the same issuer.
- Generate tokens with duplicate claims to test parsers.

Key properties to maintain:

1. Replacing the issuer with an untrusted value must never get the token accepted.
2. Removing a required claim must never get the token accepted.
3. Changing audience to another resource must never get the token accepted at the current resource server.
4. Changing token type to another profile must never get the token accepted.
5. Wrong data types must never be coerced into valid values.
6. Invalid signatures are always rejected, regardless of how valid the claims appear.
7. A token valid for resource A is not automatically valid for resource B.

Parser fuzzing and property-based testing help uncover cases missed by example tests. However, automatically generated results must still be checked against the validation contract to avoid tests that misrepresent profile rules.

## 17. Common Testing Mistakes

| Mistake | Why It Is Insufficient | Improvement |
|---|---|---|
| Testing only tokens with invalid signatures | Validator stops before checking claims | Re-sign claim-violating tokens with a trusted test key |
| Assuming **iss** and **aud** are mandatory in all JWTs | RFC 7519 makes requirements context-dependent | Author a profile manifest |
| Checking **aud** via substring | May accept forged or near-match resource identifiers | Compare exact identifiers |
| Testing only string **aud** | Misses tokens using audience arrays | Test both strings and arrays |
| Treating **typ** as a payload claim | Checks the wrong location | Inspect the JOSE header |
| Requiring every JWT to have **typ: JWT** | May conflict with access token profiles | Enforce typing per specific profile |
| Accepting ID Tokens due to shared issuer and signature | Causes cross-JWT confusion | Mutually exclusive validation rules |
| Checking only claim existence | Misses null, empty, and wrong types | Validate presence, type, and semantics |
| Removing multiple claims in one test | Unclear which condition caused rejection | Remove one claim at a time |
| Fetching issuer URLs from the token automatically | Creates trust-on-first-use or SSRF risk | Use allowlists and trusted metadata |
| Ignoring duplicate JSON members | Parsers may interpret claims differently | Standardize parser; reject duplicates where appropriate |
| Checking only response status | Side effects may still occur | Inspect database, queues, caches, and audit logs |
| Returning detailed claim errors to clients | Leaks configuration and profiles | Generic external errors, internal reason codes |
| Not fixing the clock | Time-based tests become flaky | Use a controllable clock |

## 18. Test Suite Completion Checklist

- [ ] JWT profile and validation contract are defined.
- [ ] Required claims, optional claims, and required header parameters are distinguished.
- [ ] Missing, null, wrong-type, wrong-value, and untrusted **iss** tests exist.
- [ ] Issuer-key binding is verified.
- [ ] Missing, wrong-type, wrong-identifier, and array **aud** tests exist.
- [ ] Exact audience for each resource server is checked.
- [ ] JOSE header **typ** is distinguished from payload claims and OAuth **token_type**.
- [ ] **typ** is verified per profile, including missing and wrong-type cases.
- [ ] Cross-JWT confusion tests exist, especially ID Token vs. access token.
- [ ] Each required claim is removed individually in tests.
- [ ] Null, empty, wrong-type, and invalid semantic values are tested.
- [ ] **exp**, **nbf**, **iat**, and clock skew are tested if used by the profile.
- [ ] Duplicate claim names and parser behavior are tested.
- [ ] Claim-invalid fixtures remain validly signed to test the right validation layer.
- [ ] Dedicated tests cover signature tampering.
- [ ] HTTP error mapping is checked and leaks no internal information.
- [ ] Zero side effects verified when tokens are rejected.
- [ ] Multi-issuer, multi-audience, and key rotation tests exist when supported.
- [ ] Regression tests exist for every discovered claim/profile bug.
- [ ] Tests use dedicated test keys and synthetic fixtures, never production tokens.

## 19. Self-Check Questions

1. Why cannot **iss**, **aud**, and **sub** be assumed mandatory in every JWT?
2. What data type and comparison rules apply to **iss**?
3. When a resource server receives a JWT with an array **aud**, what must it verify?
4. Why is checking audience via substring dangerous?
5. Where does **typ** live, and how does it differ from a payload claim?
6. Under RFC 9068, what **typ** values must a JWT access token carry?
7. Why might an ID Token be mistaken for an access token if only the signature is verified?
8. Which claims are required by RFC 9068?
9. Why must missing, null, empty, and wrong-type cases be tested separately?
10. Why must mismatch tests for claims generate validly signed tokens?
11. How do you test an **iss** mismatch without stopping at signature validation?
12. How can duplicate claim names cause validation differences across components?
13. When a token is invalid, how should **invalid_token** and **insufficient_scope** be distinguished?
14. How do you prove that an invalid token causes zero side effects?

## 20. References

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): registered claims, context-dependent optionality, **iss**, **aud**, **exp**, **nbf**, **iat**, **jti**, JOSE **typ**, duplicate claim names, and string comparison rules.
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html): explicit typing (§3.11), mutually exclusive validation rules (§3.12), cross-JWT confusion, and secure verification requirements.
- [RFC 9068 – JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): required claims, **typ** header, and validation requirements for JWT access tokens.
- [RFC 6750 – OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): **invalid_token** and **insufficient_scope** error handling.
- [OpenID Connect Core 1.0 – ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation): ID Token verification requirements in OpenID Connect.
