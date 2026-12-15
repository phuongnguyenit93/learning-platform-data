# Explicitly Configuring Allowed Algorithms and Required Claims

## 1. Why Must JWT Configuration Be Explicit?

A JWT library can provide several operations: decoding compact tokens, verifying signatures, checking expiration, reading claims, fetching keys from JWKS, and converting claims into a principal. These operations do not carry the same level of assurance.

Being able to read the payload only tells you what data the token contains. It does not prove the signature is valid, the issuer is trusted, the audience is appropriate, or the token belongs to the intended purpose. If an application relies on library defaults, it can inadvertently accept unexpected algorithms, skip required claims, or reuse a single validator across multiple token types.

Example of an access token:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/billing",
  "iat": 1900000000,
  "exp": 1900000300,
  "scope": "invoice:read"
}
~~~

Checking only the signature and `exp` is not enough. The resource server must also know:

- Which algorithms are allowed to sign the token?
- Which keys are allowed to verify tokens from this issuer?
- Does the issuer match the trusted configuration?
- Does the audience include the specific resource server handling the request?
- Does the token match the access token profile required by the endpoint?
- Which claims are mandatory, and what are their data types and semantics?
- How does the system react when a claim is missing, mistyped, conflicting, or unverifiable?

**Explicit configuration** turns these requirements into a contract that can be read, reviewed, tested, and operated. It also enables upgrading libraries or changing issuers without silently altering security policy.

Core principle:

> **Do not let the JWT dictate the algorithm, key source, issuer, audience, or token type accepted by the application. Those boundaries must be configured from the application's trust policy and token profile.**

This article falls under general JSON Web Token (JWT) Security and applies when integrating any JWT verification library or platform. It focuses on configuration design and validation contracts, independent of programming language or framework.

## 2. Separating Configuration into Independent Layers

Do not bundle all rules into a single enable/disable flag or one generic validate function. A reviewable configuration typically separates at least five layers:

| Layer | Question to Answer | Example Configuration |
| --- | --- | --- |
| **Token profile** | What type of JWT does the endpoint accept? | OAuth JWT Access Token per RFC 9068. |
| **Issuer trust** | Who is authorized to issue tokens? | Approved issuer URI and trust record. |
| **Algorithm policy** | Which algorithms and key types are allowed? | RS256 with an RSA public key meeting minimum size. |
| **Claim policy** | Which claims are mandatory, and with what types/semantics? | `iss`, `aud`, `sub`, `exp`, `iat`, `jti` per profile. |
| **Runtime policy** | How are clock skew, caching, rotation, and errors handled? | Bounded clock skew, rate-limited JWKS refresh. |

These layers are related, not interchangeable:

- An algorithm allowlist does not identify the issuer.
- A correct issuer does not automatically make the audience right.
- A valid signature does not prove the token belongs to the right profile.
- A claim's presence does not prove its value has the right type or authority.
- A library reporting `signature valid` does not mean full authorization succeeded.

## 3. Configuring the Signature Algorithm Allowlist

The JOSE header includes an `alg` field specifying the algorithm used for the JWS/JWT. Because this header arrives inside a sender-supplied token, the verifier must check it against the configured policy.

### 3.1. Never Let the Token Choose the Algorithm

A JWT can declare:

~~~json
{
  "alg": "HS256",
  "kid": "key-01"
}
~~~

If the application simply reads `alg` and passes it straight to the library without an allowlist, an attacker can try algorithms or key interpretations the application did not anticipate.

Rules:

1. Pre-configure the allowed algorithm set per issuer and token profile.
2. When receiving a token, read `alg` as untrusted data.
3. Reject if `alg` is not in the allowlist.
4. Select only keys compatible with the policy-permitted algorithm.
5. Verify the signature using the selected algorithm and key.

Do not use a single overly broad configuration for all issuers or JWT types simply because the library supports many algorithms.

### 3.2. Rejecting `alg: none` in Signed Access Tokens

The `none` algorithm denotes a JWS without a signature. For access tokens requiring integrity protection, the verifier must reject unsigned tokens per configured profile.

Do not enable unsecured JWT support merely for compatibility with unexpected tokens or test data in production. If a special protocol genuinely needs unsigned JWTs, it must have an isolated profile, trust boundary, and endpoint; never share a validator with signed access tokens.

### 3.3. Never Mix HMAC and Asymmetric Signatures Arbitrarily

HMAC such as HS256 uses the same secret to sign and verify. Any party possessing the secret can mint new tokens.

Asymmetric signatures such as RS256, PS256, or ES256 use a private key to sign and a public key to verify. Resource servers can hold only the public key, reducing the number of components capable of issuing tokens.

Risks of mixing algorithms:

- A public key gets misinterpreted as an HMAC secret.
- A validator allows the same key to be used with multiple incompatible algorithms.
- A service that only needs verify rights holds a secret capable of signing.
- Inconsistent key rotation or key distribution configurations.

RFC 8725 requires that algorithms be explicitly verified and that each key be used with only a single algorithm. If using HMAC, the secret must be randomly generated with sufficient strength, protected like a signing key, and never derived from a user password.

### 3.4. Selecting Algorithms per Cryptographic Policy

No single algorithm fits every system. Selection should consider:

- Organization-approved cryptographic standards.
- Compatibility between the issuer and all resource servers.
- Key size and security level.
- Performance, hardware, and deployment environment.
- Key rotation and revocation capabilities.
- Token profile requirements.

Examples of common signature algorithms:

| Algorithm | Family | Configuration Notes |
| --- | --- | --- |
| RS256 | RSA PKCS#1 v1.5 with SHA-256 | Appropriate RSA key; never use the same key as an HMAC secret. |
| PS256 | RSA-PSS with SHA-256 | Configure exact padding/PSS parameters per standard. |
| ES256 | ECDSA with P-256 and SHA-256 | Accept only the matching curve and key type. |
| HS256 | HMAC with SHA-256 | Random secret of at least 256 bits and strict control over where the secret is held. |

This table is a technical illustration only. Use algorithms permitted by your organization's current cryptographic policy and properly supported by the deployed profile.

### 3.5. Key Strength Must Also Be Enforced

An `alg` allowlist is insufficient if the key is too weak or the wrong type.

- RSA requires a key size meeting standard requirements and current policy; RFC 7518 mandates a minimum of 2048 bits for relevant RSA JWA algorithms.
- HMAC requires a secret with sufficient entropy; for HS256, the key must be at least 256 bits.
- ECDSA requires the exact curve matching the algorithm; do not accept arbitrary curves.
- Never use an encryption key to verify signatures.
- Reject keys with missing, malformed, or cryptographically invalid parameters.

Never relax validation checks just to accept a legacy key. Handle key replacement through a planned migration.

## 4. Binding Each Key to the Right Issuer and Algorithm

When using JWKS, the verifier must not select a key based solely on `kid`. Key lookup requires issuer, token profile, and algorithm context.

### 4.1. `kid` Is Only a Candidate Selector

The JOSE header may contain:

~~~json
{
  "alg": "RS256",
  "kid": "billing-signing-2026-01"
}
~~~

The verifier uses `kid` to find candidates within the JWKS associated with the trusted issuer. `kid` does not prove the origin of issuance and does not make a key outside the trust store valid.

Two issuers can share `kid = key-01`. Therefore, caching and key lookup must be namespaced by issuer:

~~~text
key lookup = (trusted issuer, token profile, kid, allowed algorithm)
~~~

Do not use a single global map keyed solely by `kid` across multiple issuers.

### 4.2. Validating JWK Attributes

When a JWK publishes the following attributes, the verifier must check them per policy:

| Attribute | What to Verify |
| --- | --- |
| `kty` | Key type is compatible with the algorithm. |
| `kid` | Matches candidate key in the selected issuer/JWKS. |
| `use` | If present, must match signature usage, typically `sig`. |
| `key_ops` | If present, must permit `verify`. |
| `alg` | If present, must match the policy-allowed algorithm. |
| `crv` | For EC, curve must match the algorithm. |
| `n`, `e` | For RSA, public key parameters must be valid and sufficiently strong. |

If multiple keys share a `kid` and cause ambiguity, do not pick arbitrarily. Reject or follow a deterministic, auditable rule.

### 4.3. One Key, One Algorithm

RFC 8725 recommends using each key with only one algorithm. Never reuse the same key pair for both HS256 and RS256, or across different algorithms merely because the library allows it.

When changing algorithms:

1. Generate or select an appropriate key for the new algorithm.
2. Assign a new `kid`.
3. Publish the new public key in the JWKS.
4. Update allowlists and verifiers.
5. Switch the issuer to sign with the new key/algorithm.
6. Keep the old key for an overlap window aligned with active token lifetimes.
7. Remove the old key after old tokens expire and caches refresh.

Never change the meaning of a cached `kid` by binding it to a different key or algorithm.

### 4.4. Never Fetch Keys from Token Headers

Do not automatically fetch `jku` or `x5u` from a token's JOSE header. Do not trust an embedded header JWK as a trust anchor. Key sources must come from configuration or metadata/JWKS verified for a trusted issuer.

## 5. Required Claims: Must Be Defined per Token Profile

Under RFC 7519, registered claims such as `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, and `jti` are generally optional at the base JWT format level. A specific profile or application may make a subset mandatory.

Therefore, there should not be one single required-claims list applied to every JWT. Define the token profile first, then configure mandatory claims and their semantics accordingly.

### 5.1. Examples of Different Profiles

| Token Profile | Claims/Headers to Note | Purpose |
| --- | --- | --- |
| JWT Access Token per RFC 9068 | `iss`, `exp`, `aud`, `sub`, `client_id`, `iat`, `jti`; `typ` `at+jwt` | Resource server verifies an access token. |
| OIDC ID Token | `iss`, `sub`, `aud`, `exp`, `iat`; `nonce` when sent in auth request; other OIDC checks | OIDC client verifies login result. |
| DPoP Proof per RFC 9449 | `typ` `dpop+jwt`; `jti`, `htm`, `htu`, `iat`; `ath` when proof accompanies access token at resource server; `nonce` when required | Proves key possession for a request. |
| Internal application JWT | Per private contract, typically `iss`, `aud`, `exp`, and subject identifier | Exchanging context between trusted components. |

This table provides orientation and does not replace each profile's full specification. For example, an RFC 9068 access token has its own mandatory claim set; do not copy it verbatim to an OIDC ID Token or DPoP proof.

### 5.2. Required Claims Configuration Must Be Meaningful

Example of a resource server accepting only RFC 9068 JWT access tokens:

~~~yaml
token_profile: oauth_jwt_access_token
required_header:
  typ: at+jwt
required_claims:
  - iss
  - exp
  - aud
  - sub
  - client_id
  - iat
  - jti
expected_issuer: https://identity.example.test
expected_audience: https://api.example.test/billing
~~~

This is an illustrative configuration. The application must enforce all RFC 9068 requirements, including signature, data types, algorithm, issuer, audience, and time rules.

### 5.3. Do Not Confuse Claim Presence with Claim Validity

A library may support a `required claims` list that only checks whether the key exists. That is insufficient.

For example:

~~~json
{
  "iss": 123,
  "sub": {},
  "aud": [],
  "exp": "tomorrow",
  "iat": -1
}
~~~

Fields may be present yet have invalid types or values. The validator must verify:

- Claim is present when required by profile.
- JSON type is correct.
- Value is non-empty if required by profile.
- Semantics are appropriate.
- Cross-claim relationships are valid.

## 6. Validating Issuer and Audience Accurately

### 6.1. Issuer Must Match Exactly

The issuer identifies the namespace and token-issuing party. Never match issuers using prefixes, substrings, or domain suffixes.

If expected configuration is:

~~~text
https://identity.example.test
~~~

then the following are different issuers:

~~~text
https://identity.example.test/tenant-a
https://identity.example.test.attacker.example
https://attacker.example/identity.example.test
~~~

The verifier should obtain the expected issuer from an approved trust registry/configuration. Never use an unverified `iss` as an arbitrary URL to fetch Discovery or JWKS.

### 6.2. Audience Must Target the Current Recipient

Audience can be a string or array in JWT. The verifier must check for the current resource server's own identifier per profile:

~~~text
expected audience = https://api.example.test/billing
~~~

Never accept a token merely because the audience shares a hostname or prefix. Never treat `scope` as a substitute for `audience`.

### 6.3. Do Not Skip Audience Checks Behind a Gateway

A token intended for an API Gateway is not automatically intended for backend services. A backend must have its own audience or receive a token/assertion issued specifically for it through an explicit trust mechanism, such as OAuth Token Exchange.

### 6.4. Validating `aud` Data Types

The verifier must properly handle `StringOrURI` or an array of audiences per profile. If the profile requires a single audience, reject tokens that fail that rule. Never coerce arbitrary JSON types into strings for comparison.

## 7. Configuring Time and Claim Lifecycle Rules

### 7.1. `exp` Is Mandatory per Profile

If the profile requires `exp`, tokens missing `exp` must be rejected. Never treat a token missing `exp` as never-expiring.

`exp` is a `NumericDate`, representing seconds since the epoch. Do not accept date-time strings or invalid numeric types merely because a library can convert them.

### 7.2. `nbf` and Clock Skew

If a token includes `nbf`, the verifier must reject the token before that time, allowing only small clock drift permitted by policy.

Clock skew must be explicitly configured and kept reasonable. An overly wide window extends the acceptance period of expired or not-yet-valid tokens.

### 7.3. `iat` and Token Age

`iat` indicates issuance time. When required by the profile, the claim must be a `NumericDate` and must not lie too far in the future beyond clock skew.

Some systems also cap maximum token age, for example:

~~~text
now - iat <= maximum_token_age
~~~

This is an additional application policy; do not confuse it with `exp`. A token may not be expired yet still be too old for a sensitive operation.

### 7.4. `jti` Does Not Prevent Replay by Itself

`jti` is a token identifier. Requiring `jti` to be present does not make a token one-time-use and does not automatically prevent replay.

To detect token reuse, the server must maintain state or use an appropriate sender-constrained/proof-of-possession mechanism. For standard bearer access tokens, do not assume `jti` provides replay protection by itself.

## 8. Validating Claim Data Types and Schemas

A token profile should define a schema for every claim used.

| Claim | Typical Type | Required Checks |
| --- | --- | --- |
| `iss` | String | Exact match against trusted issuer. |
| `sub` | String | Non-empty; map principal per issuer. |
| `aud` | String or array of strings | Verify recipient per profile. |
| `exp`, `nbf`, `iat` | NumericDate | Valid numeric type and time rules. |
| `jti` | String | Format/length per policy; replay state if required. |
| `client_id` | String | Matches client/grant per profile. |
| `scope` | String in OAuth access token profile | Parse per scope rules; no substring matching. |
| `roles` | Typically array per application contract | Accept only defined values; check namespace/scope. |
| `permissions` | Array or contract-defined structure | Validate each permission and authoritative source. |
| `tenant_id` | String or schema-defined identifier | Cross-check current membership and resource. |

### 8.1. Avoid Permissive Type Coercion

Never automatically convert:

- Numbers to strings.
- Strings to booleans.
- Objects to arrays.
- `null` values to privileged defaults.

For example, if policy requires `scope` to be a space-delimited string, a JSON array `scope` should not be accepted unless the application profile explicitly defines that format.

### 8.2. Parse `scope` by Exact Tokens

Never check `scope` with a substring check:

~~~text
if "invoice:read" appears anywhere in scope:
    allow
~~~

Values like `invoice:read-all` or `x-invoice:read` must not be confused with the `invoice:read` scope.

Parse `scope` into discrete elements according to the profile and compare exact elements. Likewise, never match roles via substring search inside an arbitrary stringified JSON value.

### 8.3. Custom Claims Need Namespaces and Owners

Claims such as `tenant_id`, `department`, `risk_level`, `roles`, or `permissions` are application conventions. Define:

- Which issuer has authority to assert them?
- Does the claim apply globally, per tenant, or per resource?
- What are the valid type and domain values?
- How rapidly can the claim change?
- Must it be cross-checked against current state?
- Which APIs are permitted to rely on the claim for decisions?

Never treat a custom claim as authoritative simply because it resides inside a validly signed JWT.

### 8.4. Handling Duplicate JSON Members

JWT payloads and JOSE headers are JSON. JSON objects can contain duplicate member names in malformed data or payloads crafted to exploit parser differentials.

Different parsers may interpret duplicate members differently, such as using the first or last value. This discrepancy can cause the verification component and the claim-consuming component to interpret the token differently.

Per JWT BCP guidance, parsers should reject JSON with duplicate members or ensure all components follow the same deterministic rule. For security data, rejecting ambiguous structures is the safer choice.

## 9. Configuring JOSE Headers and Token Profiles

Not only payload claims need checking; JOSE headers must also conform to policy.

### 9.1. `typ`

`typ` helps distinguish token profiles. For example, RFC 9068 JWT access tokens use `at+jwt`; DPoP proofs use `dpop+jwt`.

If the profile requires `typ`, the verifier must enforce the exact value. Do not trust `typ` merely because the token declares it; signature and issuer must still be verified.

### 9.2. `kid`

`kid` selects a key from a trusted JWKS. If `kid` is missing and multiple candidate keys exist, do not pick the first key. If `kid` does not exist, refresh JWKS with rate limiting and reject if no key is found.

### 9.3. `crit`

The `crit` JOSE header parameter indicates critical extensions that the verifier must understand and process. If a token contains `crit` listing an extension unsupported by the library or application, reject the token. Never ignore `crit` and continue verification as though the extension were absent.

### 9.4. `jku`, `x5u`, and `jwk`

Never automatically fetch keys from `jku` or `x5u` URLs supplied by a token. Never use an embedded header JWK as a trust anchor. Only use key sources bound to the issuer via trust policy.

### 9.5. `cty` and Nested JWTs

`cty` describes the content type of the inner protected content, which can relate to nested JWT/JWE. Never use `cty` in place of `typ` to distinguish an access token from an ID Token.

If the application supports nested JWTs, explicitly define:

- Whether the outer layer is JWE or JWS.
- What JWT type the inner layer is.
- Decryption/verification order.
- Which issuer, audience, and profile apply to each layer.
- How encryption and signature algorithms are allowlisted.

Never automatically accept any arbitrary nested structure the library is capable of parsing.

## 10. One Token Profile, One Dedicated Validator

RFC 8725 recommends that distinct JWT types use mutually exclusive validation rule sets so that a token valid in one profile cannot be accepted in another.

Example:

~~~text
validateBillingAccessToken(...)
validateOidcIdToken(...)
validateDpopProof(...)
validateOAuthClientAssertion(...)
validateLogoutToken(...)
~~~

These are conceptual names. The essential point is that each validator maintains its own configuration for issuer, audience, algorithm, `typ`, required claims, time rules, and profile-specific conditions.

### 10.1. No `validateAnyJwt` for All Endpoints

A generic function that merely verifies the signature and returns claims can be misused at another endpoint. If an endpoint does not know the token profile, it cannot enforce all required constraints.

Each endpoint must predefine the token type it accepts. A request must never choose its own validator via an unverified claim.

### 10.2. Do Not Share Configurations Just Because the Issuer Is the Same

The same issuer may issue:

- OIDC ID Tokens to clients.
- OAuth access tokens to resource servers.
- Client assertions to the token endpoint.
- Logout tokens for back-channel logout.
- Client-created DPoP proofs.

They may differ in audience, `typ`, key policy, and claims. Same issuer does not mean same purpose.

### 10.3. Dedicated Signing Keys Are an Additional Defense Layer

An issuer can use separate key pairs for different profiles. That reduces the risk of cross-JWT confusion, but does not replace issuer/audience/type validation.

If the verifier accepts the wrong audience or `typ`, using separate keys still cannot fix weak validator logic.

## 11. Complete Sample Configuration for a JWT Access Token

Below is a conceptual configuration for a Billing API accepting RFC 9068 access tokens. Field names are illustrative conventions, not the schema of a specific library.

~~~yaml
jwt_validation:
  profile: oauth_jwt_access_token
  enabled: true

  issuer:
    expected: https://identity.example.test
    discovery_source: trusted_issuer_registry
    exact_match: true

  audience:
    expected:
      - https://api.example.test/billing
    match_mode: exact_membership
    reject_unexpected_multi_audience: true

  signature:
    required: true
    allowed_algorithms:
      - RS256
    reject_none: true
    require_algorithm_key_binding: true
    minimum_rsa_bits: 2048

  jwks:
    source: issuer_verified_metadata
    allowed_hosts:
      - identity.example.test
    require_https: true
    cache_ttl_seconds: 300
    unknown_kid_refresh_rate_limited: true

  jose_header:
    required_typ: at+jwt
    reject_unsupported_critical_headers: true
    reject_untrusted_key_urls: true

  required_claims:
    - iss
    - exp
    - aud
    - sub
    - client_id
    - iat
    - jti

  claim_types:
    iss: string
    sub: non_empty_string
    aud: string_or_array_of_strings
    exp: numeric_date
    iat: numeric_date
    jti: non_empty_string
    client_id: non_empty_string
    scope: space_delimited_string

  time:
    clock_skew_seconds: 30
    reject_future_iat_beyond_skew: true
    maximum_token_age_seconds: 900

  parsing:
    reject_duplicate_json_members: true
    reject_malformed_base64url: true
    reject_unknown_profile_extensions: true

  failure:
    invalid_signature: reject
    invalid_issuer: reject
    invalid_audience: reject
    missing_required_claim: reject
    wrong_claim_type: reject
    unsupported_algorithm: reject
    unknown_key_after_refresh: reject
    metadata_or_jwks_unavailable: reject_unless_trusted_cache_policy_allows
~~~

Values such as TTL, clock skew, and maximum token age must be chosen based on your threat model and actual token lifetimes. Never copy example numbers straight into production without evaluation.

### 11.1. Separate Configuration by Environment

Issuers, audiences, key sets, and algorithms across development, staging, and production must be managed separately. Never allow production to inadvertently accept test tokens or test keys.

### 11.2. Never Let Request-Provided Parameters Override Policy at Runtime

Clients must never be able to pass parameters such as `allowed_algorithms`, `expected_issuer`, or `required_claims` to alter the validator. Those values must come from governed configuration and controlled deployments.

## 12. Verification Pipeline During Library Integration

A clearly ordered verification pipeline:

~~~mermaid
flowchart TD
    A["Endpoint receives credential"] --> B["Select token profile by endpoint"]
    B --> C["Obtain issuer from trust configuration"]
    C --> D["Obtain verified metadata/JWKS"]
    D --> E["Parse compact JWT with limits"]
    E --> F["Check JOSE header against allowlist"]
    F --> G["Select key matching issuer/kid/alg"]
    G --> H["Verify signature"]
    H --> I["Check iss and aud"]
    I --> J["Check typ and required claims"]
    J --> K["Check data types and time rules"]
    K --> L["Create verified principal"]
    L --> M["Authorization on action/resource"]
    M --> N["ALLOW or DENY"]
~~~

### 12.1. Input Size and Format Limits

Before parsing, bound:

- Total compact JWT size.
- Header and payload sizes.
- Length of `kid` and string fields.
- Number of elements in array claims.
- JSON nesting depth if supported by the parser.
- JWKS response size and number of JWKs.

This reduces the risk of CPU/memory exhaustion or malformed input crashing the parser.

### 12.2. Parse Does Not Mean Verify

Libraries often expose decode/parse functions that do not verify signatures. Never use their output as a principal, role, or permission.

Claims may enter the authorization flow only after the token passes the full validation profile. If the application needs to inspect the header beforehand to pick a key, treat the header as untrusted data and restrict its use strictly within the configured allowlist.

### 12.3. Never Create a Partial Principal

If the signature is valid but the audience is wrong, do not create an authenticated principal. If a token lacks a required claim or violates the profile, do not let partial claims reach business logic.

Verification output should have a clear state: a verified token under a specific profile, or reject. Never return an incomplete principal object upon validation failure.

## 13. Pseudocode: Validation with Explicit Configuration

~~~text
function validateAccessToken(compactJwt, endpointProfile):
    profile = trustedValidationConfig.get(endpointProfile)
    if profile is null or not profile.enabled:
        return REJECT

    if compactJwt is empty or size(compactJwt) > profile.maxTokenBytes:
        return REJECT

    header = parseUntrustedJoseHeader(compactJwt)
    if header.alg not in profile.signature.allowedAlgorithms:
        return REJECT
    if header.alg == "none" and profile.signature.required:
        return REJECT
    if profile.joseHeader.requiredTyp exists
       and header.typ != profile.joseHeader.requiredTyp:
        return REJECT
    if containsUnsupportedCriticalHeader(header.crit):
        return REJECT

    issuer = profile.issuer.expected
    key = trustedKeyStore.find(
        issuer = issuer,
        kid = header.kid,
        algorithm = header.alg,
        profile = profile.name
    )
    if key is null:
        key = refreshTrustedJwksWithRateLimit(issuer, profile)
    if key is null:
        return REJECT

    if not keyCompatibleWithAlgorithm(key, header.alg):
        return REJECT
    if not verifySignature(compactJwt, key, header.alg):
        return REJECT

    claims = parseVerifiedClaims(compactJwt)
    if not hasAllRequiredClaims(claims, profile.requiredClaims):
        return REJECT
    if not claimsMatchDeclaredTypes(claims, profile.claimTypes):
        return REJECT
    if claims.iss != profile.issuer.expected:
        return REJECT
    if not exactAudienceMatch(claims.aud, profile.audience.expected):
        return REJECT
    if not validTimeClaims(claims, profile.time):
        return REJECT
    if not profileSpecificRulesPass(header, claims, profile):
        return REJECT

    return VERIFIED_TOKEN(
        profile = profile.name,
        issuer = claims.iss,
        subject = claims.sub,
        claims = claims
    )
~~~

This pseudocode illustrates the integration contract, not a specific library API. In practice, rely on the signature verification and claim validation mechanisms of a vetted library; never hand-roll cryptographic algorithms or compare signatures via string operations.

## 14. Mapping Library Errors to Safe Outcomes

A library can return various error types:

- Token malformed.
- Unsupported algorithm.
- Key not found.
- Signature invalid.
- Issuer mismatch.
- Audience mismatch.
- Expired/not-yet-valid.
- Missing claim.
- Claim type invalid.
- Unsupported critical header.
- JWKS/network failure.

The application should map them into clear outcome categories:

| Category | Behavior |
| --- | --- |
| Invalid credential | Reject the authentication request; do not create a principal. |
| Invalid token profile | Reject token due to wrong type or semantics. |
| Trust configuration error | Reject and alert operations; never broaden trust. |
| Key source unavailable | Use cache only if permitted by policy and the key was previously trusted; otherwise reject. |
| Internal validation error | Never turn an error into ALLOW; record safely and return an appropriate error. |

### 14.1. Never Catch Errors and Ignore Them

Dangerous pattern:

~~~text
try:
    verify(token)
catch any_error:
    continue_request()
~~~

Verification errors must result in rejection or a controlled error state. Never continue the request using previously decoded claims.

### 14.2. Do Not Expose Too Many Details to Callers

Public responses should avoid revealing:

- Internal trusted issuers.
- Which `kid` is active.
- Key store structure.
- Signature failure specifics.
- Existence of a subject or grant.

Technical details belong in protected audit/logs with a correlation ID and without raw tokens.

## 15. Key Rotation and Allowlist Changes

Algorithm or key changes must be rolled out under a controlled process.

### 15.1. Normal Rotation

~~~text
1. Generate a new key pair matching the new/current algorithm.
2. Publish the new public key to JWKS.
3. Resource servers refresh and verify the new key.
4. Issuer begins signing new tokens with the new key.
5. Old tokens continue verifying during the defined overlap.
6. Old tokens expire.
7. Remove the old public key from JWKS and cache per policy.
~~~

### 15.2. Algorithm Migration

When migrating from RS256 to PS256:

- Add the new algorithm to the allowlist in a controlled release.
- Publish a PS256-compatible key with a new `kid`.
- Verify all resource servers properly support the algorithm.
- Switch the issuer to sign with the new algorithm.
- Monitor old vs. new algorithm tokens.
- Remove the old algorithm once old tokens expire and relevant clients have migrated.

Do not leave a broad allowlist in place indefinitely for compatibility. Do not reuse the same key across multiple algorithms during migration if it violates key policy.

### 15.3. Compromised Key

If a signing key is exposed:

- Stop signing with that key.
- Add its `kid` to an emergency deny policy.
- Revoke or rotate the key.
- Force resource servers to refresh/invalidate caches via emergency procedure.
- Assess previously issued tokens.
- Audit and investigate impact scope.

Simply deleting the key from JWKS may be insufficient if resource servers still hold the old key in cache.

## 16. Testing Algorithm and Claims Configuration

Tests must prove valid tokens are accepted and out-of-profile tokens are rejected. Using validly signed tokens with the wrong audience/type/claim is critical for catching weak validators.

### 16.1. Algorithm Tests

~~~text
Token using allowlisted algorithm and matching key
    -> may proceed with validation

Token using out-of-allowlist algorithm
    -> reject

Token using alg = none
    -> reject

Token using HS256 when profile allows only RS256
    -> reject

Token using key type incompatible with alg
    -> reject

RSA key weaker than policy
    -> reject

JWK with use = enc or key_ops lacking verify
    -> reject

Same kid but different issuer
    -> no cross-issuer key reuse
~~~

### 16.2. Required Claims Tests

- Missing `iss`.
- Missing `aud`.
- Missing `exp`.
- Missing `sub` or `client_id` in a profile requiring them.
- Missing `iat` or `jti` in a profile requiring them.
- Claim present but wrong type.
- `NumericDate` is a string or invalid value.
- `scope` is an object/array when profile requires a string.
- `scope` contains a similar substring without the exact element.
- Custom claim has a value outside the permitted domain.

### 16.3. Issuer and Audience Tests

- Exact valid issuer.
- Different issuer sharing the same hostname.
- Forged issuer with a similar prefix/suffix.
- Valid string audience.
- Audience array containing the profile recipient.
- Audience containing only another API.
- Audience with a different path.
- Gateway-targeted token sent directly to backend.

### 16.4. JOSE Header Tests

- `typ` matches profile.
- Wrong or missing `typ` in a mandatory profile.
- `crit` contains an unsupported extension.
- Non-existent `kid`.
- Duplicate `kid` across multiple JWKs causing ambiguity.
- `jku`/`x5u` pointing to untrusted host.
- Embedded JWK containing private key material.
- Oversized or malformed header.

### 16.5. Time and Parser Tests

- Expired token.
- Token before `nbf`.
- `iat` too far in the future.
- Token exceeding maximum policy age.
- JSON header/payload with duplicate members.
- Malformed Base64url.
- Oversized payload or overly deep JSON.
- Clock skew at permitted boundary and outside boundary.

### 16.6. Profile Separation Tests

- Valid ID Token sent to the access-token validator.
- Valid Access Token sent to the ID Token validator.
- DPoP proof sent instead of an access token.
- Client assertion sent to a resource API.
- Internal business JWT sent to an OAuth endpoint.
- Token sharing issuer/key but wrong audience and `typ`.

## 17. Common Pitfalls

| Mistake | Risk | Prevention |
| --- | --- | --- |
| Using library defaults without review | Algorithm or claim checks may be inadequate. | Explicitly configure algorithm, issuer, audience, profile, and required claims. |
| Taking `alg` from the token as policy | Algorithm confusion. | Independent allowlist per issuer/profile. |
| Allowing `none` | Unsigned tokens accepted. | Require signatures for access tokens per profile. |
| Mixing HMAC and asymmetric keys | Public key mistaken for secret, or multiple parties gain signing rights. | Separate algorithms, key types, and sign/verify privileges. |
| Reusing one key for multiple algorithms | Increases confusion and key-policy violations. | Bind one key to one algorithm. |
| Selecting keys by `kid` alone | Wrong issuer's key used. | Lookup keys by issuer, profile, and algorithm. |
| Checking only claim presence | Mistyped or semantically invalid values accepted. | Schema/type/semantic validation. |
| Applying one required-claims list to all JWTs | Rejects valid tokens or accepts wrong-profile tokens. | Define required claims per specific profile. |
| Skipping `aud` check | Tokens intended for other APIs accepted. | Exact audience matching. |
| Matching `scope` by substring | Similar-looking permissions mistaken for real ones. | Parse and compare `scope` by exact tokens. |
| Ignoring `crit` | Critical extensions go unhandled. | Reject unsupported critical headers. |
| Treating decode as verify | Unauthenticated claims used for authorization. | Use claims only after full validation. |
| Catching all exceptions and continuing | Verification failures become ALLOW. | Fail closed per policy. |
| Fetching `jku`/`x5u` from token | SSRF or attacker-controlled keys. | Use JWKS from verified issuer trust. |
| Not checking duplicate JSON members | Parsers may interpret the payload differently. | Reject ambiguous JSON or enforce unified strict parser behavior. |
| Skipping negative profile tests | Cross-JWT confusion goes undetected. | Negative tests covering issuer, audience, `typ`, and claims. |

## 18. JWT Library Integration Checklist

Before promoting a validator to production, answer:

1. **Profile:** What JWT types does the endpoint accept, and which standard profiles apply?
2. **Library behavior:** Which operations only decode, and which genuinely verify?
3. **Algorithm allowlist:** Which algorithms are allowed; are `none` and out-of-policy algorithms rejected?
4. **Key policy:** Are key type, size, curve, `use`, `key_ops`, and `alg` enforced?
5. **Issuer binding:** Which trust registry supplies the issuer, and is exact matching enforced?
6. **Audience:** Is expected audience configured for the current recipient?
7. **Required claims:** Does the mandatory list derive from the exact profile?
8. **Claim schema:** Are types, value domains, and cross-claim constraints validated?
9. **JOSE header:** Are explicit policies set for `typ`, `kid`, `crit`, and key URL parameters?
10. **Time:** Are `exp`, `nbf`, `iat`, clock skew, and maximum token age configured?
11. **Key source:** Is JWKS bound to the issuer; is unknown-`kid` refresh rate-limited?
12. **Profile separation:** Do ID Tokens, access tokens, DPoP proofs, and assertions have separate validators?
13. **Failure behavior:** Do missing claims, wrong types, key-source outages, and internal errors fail closed?
14. **Logging:** Do logs avoid raw tokens and secrets?
15. **Rotation:** Do key/algorithm changes support overlap, cache invalidation, and emergency revocation?
16. **Testing:** Are positive/negative tests in place for `alg`, key, `iss`, `aud`, `typ`, claims, time, and parser?
17. **Review:** Is security configuration reviewed and version-controlled like code?

## 19. Key Takeaways

- Decoding a JWT is not verifying a JWT. Only use claims after a token passes full profile validation.
- Algorithms must be configured via an allowlist independent of the JOSE header; reject out-of-policy algorithms and `none` in signed access tokens.
- Every key must be bound to the right issuer, key type, and a single algorithm per key policy.
- Required claims must be defined per token profile; RFC 7519 does not make every registered claim mandatory for all JWTs.
- Present claims still require validation of type, value domain, and semantics.
- Verify issuer and audience exactly; never use prefixes, substrings, or `scope` as substitutes for audience.
- `typ`, `crit`, `kid`, and other JOSE headers must be handled per profile and trust policy.
- Use dedicated validators with mutually exclusive validation rules for ID Tokens, access tokens, DPoP proofs, client assertions, and business tokens.
- Time policies, JWKS caches, unknown-`kid` refreshes, and key rotation must have explicit bounds.
- Verification errors or missing evidence must never turn into ALLOW; never write raw tokens to logs.

**Technical references:** RFC 7519 (JSON Web Token); RFC 7515 (JSON Web Signature); RFC 7517 (JSON Web Key); RFC 7518 (JSON Web Algorithms); RFC 7638 (JSON Web Key Thumbprint); RFC 8725 (JSON Web Token Best Current Practices); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); OpenID Connect Core 1.0; RFC 9449 (OAuth 2.0 Demonstrating Proof of Possession). These standards define JWT format, algorithms, keys, and token profiles; library configuration must faithfully implement the trust policy and profile requirements accepted by the application.
