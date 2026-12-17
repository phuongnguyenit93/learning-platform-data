# Algorithm Allowlists and Preventing Algorithm Confusion

JSON Web Tokens (JWTs) are commonly used to carry claims between an OpenID Provider/Authorization Server and a client or resource server. For signed JWTs, the recipient must verify the signature before trusting the payload. A severe security flaw occurs when an application lets the `alg` field in a JWT dictate the algorithm or key interpretation without binding it to a configured trust policy. Attackers can exploit differences between symmetric and asymmetric algorithms, or how libraries process keys, to craft forged tokens that get accepted. This class of vulnerability is commonly known as **algorithm confusion**.

The core defense is configuring an **algorithm allowlist** per issuer, token type, and intended purpose. The JWT header is data supplied by the sender and must be treated as untrusted until the token is verified. A resource server must never let `alg`, `jku`, `x5u`, `kid`, or other headers expand the set of algorithms, keys, or key sources it trusts.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, signing algorithms and key selection are part of verifying access tokens, ID tokens, and configuring JWKS. The examples in this lesson apply across all platforms, languages, and libraries; they do not depend on Java, Spring, or Spring Security.

## 1. JWT, JWS, and the Role of `alg`

JWT is a format for representing claims. A JWT can be protected by a signature/MAC under JSON Web Signature (JWS), encrypted under JSON Web Encryption (JWE), or combine structures per profile. A compact JWS JWT typically has three Base64URL parts separated by dots:

```text
BASE64URL(protected-header).
BASE64URL(payload).
BASE64URL(signature)
```

The protected header typically contains JOSE metadata such as `alg`, `kid`, and possibly `typ`. Example:

```json
{
  "alg": "RS256",
  "kid": "issuer-signing-key-2026-01",
  "typ": "at+jwt"
}
```

`alg` indicates the algorithm used to produce the signature/MAC. It is not a trusted instruction telling the recipient to choose any arbitrary algorithm. The recipient must have its own policy—for example, issuer `https://id.example.org` is only allowed to use `RS256` for access tokens. If the header states `HS256`, the resource server must reject it even if the library is capable of verifying HS256.

### Do Not Verify by Merely Decoding the JWT

Base64URL is only an encoding, not encryption or proof of integrity. Anyone holding the token can read the JWS header/payload and construct a different payload. Only after verifying the signature or MAC with the right key and an allowed algorithm may the recipient trust the claims.

Do not use `sub`, `role`, `scope`, `aud`, `iss`, or `exp` from an unverified payload to grant permissions, select a tenant, or decide the resource server. Parsing a JWT to read the header for key lookup is merely processing untrusted data, not verification.

## 2. What Is an Algorithm Allowlist?

An algorithm allowlist is the set of algorithms permitted by the application or issuer configuration. The verifier only accepts a token when the algorithm in the header is within the permitted set **and** matches the token type, issuer, key type, and security profile in use.

Example policy:

| Issuer | Token Type | Allowed Algorithms | Expected Key Type |
|---|---|---|---|
| `https://id.example.org` | JWT access token | `RS256` | RSA public key from issuer's JWKS |
| `https://login.example.net` | ID token | `ES256` | EC P-256 public key from OP's JWKS |
| `https://workload.example.org` | JWT access token | `PS256` | RSA public key from registered JWKS |

This is an illustrative example only. The application must derive its actual policy from configuration and the contract with the issuer. Do not create overly broad allowlists such as "every algorithm supported by the library" or "all asymmetric algorithms."

### Allowlists Must Be Bound to Issuer and Token Purpose

A system may trust multiple issuers, each with a different signing configuration. A single issuer may also issue multiple types of JWTs for different purposes. Therefore, there should not be a single global configuration accepting all algorithms for all tokens.

For example, an orders API verifier may accept access tokens from one issuer with `RS256`, while an OIDC client verifies ID tokens from another OP with `ES256`. These two policies should be kept separate. Do not allow an ID token to be used as an access token merely because both have valid signatures.

## 3. Common Signature Algorithm Families

JOSE algorithms use keys differently. Resource servers need to understand algorithm families to avoid key mix-ups and misconfiguration.

| Algorithm | Algorithm Family | Verification Key | Notes |
|---|---|---|---|
| `HS256` | HMAC with SHA-256 | Shared secret | Signer and verifier share the same secret; every verifier holding the secret can sign tokens itself |
| `HS384`, `HS512` | HMAC with SHA-384/SHA-512 | Shared secret | Also symmetric algorithms |
| `RS256` | RSASSA-PKCS1-v1_5 with SHA-256 | RSA public key | Private key signs, public key verifies |
| `RS384`, `RS512` | RSA PKCS#1 v1.5 | RSA public key | Select per agreed profile |
| `PS256`, `PS384`, `PS512` | RSA-PSS | RSA public key | PSS padding; requires proper library profile support |
| `ES256` | ECDSA with P-256/SHA-256 | EC public key | EC key; JOSE signature uses specific encoding |
| `ES384`, `ES512` | ECDSA with corresponding curves | EC public key | Curve and hash must match the algorithm |
| `EdDSA` | EdDSA, typically Ed25519/Ed448 per profile | OKP public key | Use only when supported by issuer, library, and profile |

Not every algorithm is suitable for every environment. Choose one or a few strong algorithms that are well-supported by the library and safely operable. Do not enable legacy algorithms solely for compatibility without assessing the risk.

### Symmetric vs. Asymmetric Algorithms

With HMAC such as `HS256`, the same secret is used to sign and verify. If multiple APIs hold the secret to verify tokens, any compromised API can forge tokens that other APIs will accept.

With RSA/ECDSA/EdDSA, the issuer keeps the private key to sign; resource servers only need the public key to verify. The public key does not allow creating valid signatures. This model is typically better suited when multiple resource servers must verify tokens from the same authorization server.

## 4. What Is Algorithm Confusion?

Algorithm confusion occurs when a verifier lets the token or an untrusted input alter how verification is performed. A classic form occurs when an application expects JWTs signed with RSA, yet allows the library to interpret tokens as HMAC. An attacker takes the publicly available RSA public key and uses its bytes as an HMAC secret to produce an `HS256` signature. If the verifier mistakes the public key for an HMAC secret, the forged token can pass verification.

Example of a flawed scenario:

1. The issuer signs access tokens using `RS256` with an RSA private key.
2. The resource server fetches the RSA public key from JWKS to verify.
3. The application invokes the verifier without pinning the algorithm; the library selects the algorithm based on the `alg` header.
4. The attacker constructs a new JWT, sets `alg=HS256`, and signs it with HMAC using the bytes of the RSA public key.
5. If the verifier uses the same public key as an HMAC secret, the forged signature may be accepted.

Mitigation: configure the verifier to accept only `RS256` for that issuer/token, enforce the proper RSA public key type, and reject any algorithm not in the allowlist. Never let a header algorithm convert a public key into a shared secret.

### Attack and Defense Flow Illustration

```mermaid
flowchart TD
    A[API receives untrusted JWT] --> B[Read protected header]
    B --> C{Does verifier have allowlist per issuer/token?}
    C -- No --> D[Library may choose algorithm based on alg]
    D --> E[Risk of key/algorithm confusion]
    E --> F[Forged token may be accepted]
    C -- Yes --> G[Check if alg is in allowlist]
    G --> H{Does alg match policy?}
    H -- No --> I[Reject token]
    H -- Yes --> J[Select proper key type and verify signature]
    J --> K{Is signature valid?}
    K -- No --> I
    K -- Yes --> L[Check iss, aud, exp, typ, and policy]
```

## 5. `alg=none` and Bypassed Signatures

JOSE originally defined `alg=none` for unsecured JWTs in certain specialized contexts. For access tokens or ID tokens requiring signature verification, a resource server/client must not accept unsigned tokens unless a specialized profile explicitly specifies another protection mechanism and the application is designed for it.

An implementation bug is allowing `none` or treating a token missing a signature as valid. Attackers can alter the payload and strip the signature portion if the verifier does not enforce signatures per policy. For standard JWT bearer access tokens, configuration must require an allowlisted signing algorithm and a valid signature.

Do not use configurations like "verify signature if present." If the profile requires JWS, the signature must be present and verified. If the system uses JWE or nested JWT, the exact encryption/signing layers must be verified per profile, never skipping a protection layer simply because the token parsed successfully.

## 6. Other Forms of Key Confusion

Algorithm confusion is not limited to HS/RS. A verifier can be tricked if it selects a key of the wrong type, wrong issuer, or wrong purpose.

### 6.1. Misusing Public Keys

A public key is public data, but must only be used in its configured role and algorithm. Never take a public key from JWKS and use it as an HMAC secret. Never use an arbitrary key object without checking `kty`, `use`, `key_ops`, `alg`, and the corresponding profile.

### 6.2. Confusing RSA and EC Keys

A token declaring `ES256` must be verified with the matching EC public key, not an RSA key. A token declaring `RS256` must be verified with the matching RSA public key. If the algorithm and key type do not match, reject the token; do not iterate through every key/algorithm until one verification succeeds.

### 6.3. Selecting Keys from Token-Specified Sources

JOSE headers such as `jku` or `x5u` can contain URLs pointing to a JWK Set or certificate. If the application automatically accesses these URLs without a trusted-source allowlist, an attacker can make the verifier fetch attacker-controlled keys or trigger Server-Side Request Forgery (SSRF). Do not use key URLs from an unverified token as a trust source.

The JWKS source must come from trusted issuer metadata/discovery or configuration, over HTTPS with appropriate network policies. If a profile allows `jku`/`x5u`, specific binding rules are required; do not fetch arbitrary URLs from headers by default.

### 6.4. `kid` Is Not Proof of Trust

`kid` is merely a key identifier to locate a key within a trusted key set. It does not verify the token, prove the issuer, or authorize the client to fetch keys elsewhere. If `kid` does not exist in the trusted JWKS, the verifier handles it via controlled JWKS refresh or rejects the token.

### 6.5. Cross-Issuer Key Confusion

Two issuers can use the same `kid` or even the same algorithm. Do not look up keys solely by `kid` in a global cache. Key lookup must be partitioned by trusted issuer and JWKS URI. Always verify `iss` against the issuer configuration rather than picking an issuer from an unverified payload and immediately trusting it.

## 7. Building Allowlists per Issuer and Token Type

A sound policy should clearly specify:

| Policy Component | Question to Answer |
|---|---|
| Issuer | Which authorization servers are tokens accepted from? |
| Token purpose | Is this an access token, ID token, or internal JWT? |
| Algorithm allowlist | Which algorithms are permitted for this token purpose? |
| Key type | RSA, EC, or OKP? |
| Key source | Which JWKS URI/metadata is configured as trusted? |
| Audience | Which resource server or client is the recipient? |
| Token profile/type | Is `typ=at+jwt` or a specific type required? |
| Time policy | How are `exp`, `nbf`, `iat`, and clock skew handled? |
| Rotation policy | How are new `kid`s and overlapping keys handled? |
| Failure behavior | Reject tokens when metadata/keys are unreachable, or use valid cached keys? |

Conceptual configuration example:

```yaml
issuers:
  - issuer: https://id.example.org
    token_type: access_token
    jwks_uri: https://id.example.org/.well-known/jwks.json
    allowed_algorithms:
      - RS256
    expected_key_type: RSA
    audience: https://api.example.org/orders
    required_typ: at+jwt

  - issuer: https://login.example.net
    token_type: id_token
    jwks_uri: https://login.example.net/keys
    allowed_algorithms:
      - ES256
    expected_key_type: EC
    audience: reporting-client
```

This is an illustrative configuration, not a standard schema. The main point is that each issuer/token purpose has its own policy; do not use one overly broad allowlist to verify every type of JWT in the system.

## 8. Safe Ordered JWT Verification Procedure

Verification should use a maintained and explicitly configured JOSE/JWT library. Conceptual flow:

1. Receive the token from the protocol-specified location, e.g., Bearer token in the Authorization header.
2. Check size limits, part count, encoding, and structure; reject malformed tokens.
3. Parse the protected header in untrusted mode solely to extract lookup metadata; do not use claims for authorization.
4. Determine the issuer policy from trusted configuration or the route/client bound to the issuer; do not trust an unverified `iss` to dynamically fetch metadata.
5. Check that `alg` is in the allowlist for that issuer and token purpose.
6. Select the key from the JWKS/cache belonging to the trusted issuer; check key type and key metadata.
7. Verify the signature using the exact algorithm; do not fall back to another algorithm.
8. Check `iss`, `aud`, `exp`, `nbf`, `iat`, and token type per profile.
9. For ID tokens, check OIDC rules such as `nonce`, `azp` when applicable, and `auth_time` if `max_age` was requested.
10. For access tokens, check scope/permission, client identity, sender constraint, and resource policies.
11. Only after verification completes may claims be used to make decisions.

### Do Not Equate Successful Parsing with Successful Verification

Many libraries have separate APIs for `decode/parse` and `verify`. Decode only reads structure. Only a verify function configured with issuer, algorithm, key, audience, and time checks produces a verified result. Name variables/states explicitly, such as `unverifiedHeader` and `verifiedClaims`, to avoid accidentally using the payload prior to verification.

## 9. Selecting the Right Key from JWKS

JWKS is a set of public JWKs published by the issuer. A JWK may contain fields such as:

| Field | Meaning | How to Check |
|---|---|---|
| `kty` | Key type, e.g., `RSA`, `EC`, `OKP` | Must be compatible with allowlisted algorithms |
| `kid` | Key identifier | Used to look up in the right issuer's JWKS |
| `use` | Intended use, typically `sig` or `enc` | Choose signing keys when verifying JWS |
| `key_ops` | Operations permitted on the key | Must permit verify |
| `alg` | Algorithm bound to the key if present | If present, must match the policy/algorithm being verified |
| `n`, `e` | Public components of an RSA key | Used by JOSE library; do not implement math manually |
| `crv`, `x`, `y` | Curve and public coordinates of an EC key | Must match curve/alg such as ES256 with P-256 |
| `crv`, `x` | Curve and public bytes of an OKP key | Must match supported EdDSA/curve profile |

The verifier should not select a key merely because `kid` matches. It must check key type, usage, operations, algorithm if published, and issuer/JWKS source. If multiple matching keys exist, the library must handle them per explicit profile rules; do not try every key from every issuer.

### Handling Missing `kid`

When a token has a `kid` not yet in the cache, the verifier may perform one controlled JWKS refresh from the trusted JWKS URI, then retry the lookup. Refresh frequency must be rate-limited to prevent attackers from sending endless random `kid` values to cause load or SSRF. If the key still does not exist, reject the token. Do not fetch a token-specified `jku`.

## 10. Separate Verifiers for ID Tokens and Access Tokens

ID tokens and access tokens have different audiences, purposes, and verification rules. Do not share a loosely configured verifier.

| Check | ID Token | JWT Access Token |
|---|---|---|
| Issuer | OP selected in the OIDC transaction | Trusted AS for the API |
| Audience | Must include client ID | Must include resource server/API |
| Nonce | Checked when client sent a nonce | Not applicable in the ID token sense |
| Token type | Per OIDC ID token rules | Per access token profile, e.g., `at+jwt` if applicable |
| Scope | Not the primary API permission mechanism | Check API scope/permission |
| Where verified | OIDC client | Resource server |

If a token has a valid signature but its audience is for a client, the API must reject it. If an access token has an API audience but is sent to an OIDC client as an ID token, the client must also reject it. Separating verifiers prevents cross-context token substitution.

## 11. Dangerous Configurations to Avoid

### Accepting the Algorithm from the Header

Do not configure "read `alg` and use that algorithm" without an allowlist. The header is supplied by the token sender.

### Allowing Every Algorithm Supported by the Library

Just because a library supports an algorithm does not mean the application should trust an issuer to use it. Allowlists must be narrow and operationally justified.

### Automatic Fallback from Asymmetric to Symmetric

If `RS256` verification fails, do not try `HS256` with the same key bytes. Such a fallback creates an algorithm confusion path.

### Allowing `none`

Do not allow standard access tokens/ID tokens to omit signatures. If the profile requires a signature, a missing signature is a verification failure.

### Trusting Key URLs from `jku`/`x5u`

Do not access arbitrary URLs in headers. Key sources must come from configured and controlled issuer metadata/JWKS URIs.

### Using a Global Key Cache Keyed Only by `kid`

`kid` is not unique across issuers. Partition the cache by issuer/JWKS URI and key identifier.

### Omitting `typ`, `aud`, or `iss` Checks

A valid signature only proves the token was signed by the corresponding key; it does not prove the token is meant for the current API or is the right token type. Check profile, issuer, audience, and type.

## 12. Verifier Configuration Pseudocode Example

The example below illustrates principles, not the API of any specific library:

```text
policy = trustedIssuerConfig[
    expectedIssuerForThisApi
]

unverifiedHeader = parseProtectedHeader(token)

if unverifiedHeader.alg not in policy.allowedAlgorithms:
    reject("unsupported_alg")

if unverifiedHeader.alg == "none":
    reject("unsigned_token_not_allowed")

key = trustedJwksCache[
    policy.issuer,
    unverifiedHeader.kid
]

if key is missing:
    refreshJwksOnceFromConfiguredUri(policy.jwksUri)
    key = trustedJwksCache[policy.issuer, unverifiedHeader.kid]

if key is missing or key.kty != policy.expectedKeyType:
    reject("key_not_acceptable")

verifiedClaims = verifyJws(
    token,
    key,
    algorithms = policy.allowedAlgorithms
)

requireExactIssuer(verifiedClaims.iss, policy.issuer)
requireAudience(verifiedClaims.aud, policy.audience)
requireNotExpired(verifiedClaims.exp)
requireValidNotBeforeIfPresent(verifiedClaims.nbf)
requireExpectedTokenType(unverifiedHeader.typ, policy.requiredTyp)

authorizeUsingVerifiedClaims(verifiedClaims)
```

The pseudocode emphasizes that the issuer policy and allowlist come from trusted configuration. `alg` and `kid` from the header only assist checking/lookup within bounded constraints. The verification function must explicitly receive the list of allowed algorithms; do not let the library pick an arbitrary algorithm from the token.

## 13. Error Handling and Operational Observability

The verifier must reject invalid tokens consistently while logging enough information for operations teams to investigate. It may record:

- Standardized error codes, e.g., `unsupported_alg`, `unknown_kid`, `invalid_signature`, `issuer_mismatch`, `audience_mismatch`.
- Configured issuer and API endpoint receiving the token.
- Sanitized Key ID if it contains no sensitive data.
- Correlation ID, timestamp, and policy version.
- JWKS refresh outcome or cache status without exposing credentials.

Do not log full JWTs, access tokens, ID tokens, refresh tokens, or secrets. Do not return internal details such as public key cache paths, JWKS topology, or issuer configuration to untrusted clients. API responses may use `401 invalid_token` for invalid tokens per Bearer Token Usage.

### Temporary JWKS Endpoint Unavailability

If the JWKS endpoint is unreachable, the verifier may continue using cached keys if they remain within trust policy and cache policy bounds. Do not accept new tokens with unknown `kid`s by skipping verification. When no trusted key is available for verification, fail closed: reject the token or return an appropriate service error—never disable signature verification to preserve availability.

## 14. Testing Against Algorithm Confusion

Test suites should include valid tokens and crafted tokens to verify each policy boundary. Do not test only the happy path.

| Case | Token/Header | Expected Outcome |
|---|---|---|
| Allowed algorithm, right key | `alg=RS256`, issuer's RSA key | Accept if all other claims are valid |
| Algorithm not in allowlist | `alg=HS256` when policy only allows `RS256` | Reject before key verification |
| `alg=none` | Unsigned token | Reject |
| HS/RS confusion | HS256 token using RSA public key as secret | Reject |
| Wrong key type | `ES256` but key is RSA | Reject |
| Wrong issuer | Valid signature using another issuer's key | Reject |
| Wrong audience | Valid token for another API | Reject |
| Unknown `kid` | `kid` absent from JWKS after controlled refresh | Reject |
| Unknown `jku` header | Attacker-controlled URL | Do not fetch URL; reject if disallowed by policy/profile |
| Key with `use=enc` | Using encryption key to verify JWS | Reject |
| `key_ops` lacks verify | Key does not allow verify | Reject |
| Wrong token type | ID token sent to API expecting access token | Reject |
| Tampered signature | One byte changed in payload/signature | Reject |
| JWKS endpoint error | No valid cached key for `kid` | Do not skip verification; reject or return safe service error |

Beyond unit tests, conduct integration tests against a real issuer or staging environment: key rotation, JWKS caching, issuer discovery, multiple issuers, multiple token purposes, and behavior during a planned AS algorithm change.

## 15. Safe Algorithm Changeover Procedure

Changing a signing algorithm can impact all resource servers. Compatibility planning is required:

1. Identify issuers, token types, and clients/resource servers using the old algorithm.
2. Select the new algorithm, key type, and library support; identify operational/KMS/HSM requirements.
3. Update verifiers to accept the new algorithm set within the specific issuer/token scope before the issuer begins signing with the new key.
4. Publish the new public key in JWKS; keep the old key during the required overlap window.
5. Switch the issuer to sign new tokens with the new algorithm/key.
6. Monitor token rates by `kid`/algorithm and verification errors; do not log raw tokens.
7. Wait for old tokens to expire and confirm no legitimate clients still depend on the old key.
8. Remove the old algorithm from the allowlist and the old public key from JWKS on schedule.
9. If key compromise is detected, use an emergency process to revoke the key/family and shorten overlap based on risk.

Do not add weak algorithms or loosen system-wide allowlists just to resolve one client's error. Identify the exact affected issuer and token purpose, then make minimal policy changes.

## 16. Secure Configuration Checklist

- Is there an explicit algorithm allowlist for each issuer and token purpose?
- Does the verifier reject `alg=none` and all disallowed algorithms?
- Is fallback between symmetric and asymmetric algorithms prevented?
- Is key type checked to match the algorithm?
- Are keys fetched from the JWKS/metadata of a configured trusted issuer?
- Is `kid` used only for lookup within the right issuer's JWKS?
- Are untrusted `jku`/`x5u` URLs rejected or ignored?
- Are JWKs checked for `kty`, `use`, `key_ops`, and `alg` if present?
- Is the JWKS cache partitioned by issuer and refresh rate-limited?
- Does an unknown `kid` trigger a controlled JWKS refresh and reject if still not found?
- Is the signature verified before trusting any claim?
- Are issuer, audience, expiration, and token type checked?
- Do ID tokens and access tokens have separate verifiers/policies?
- Does the system fail closed when no trusted key is available for verification?
- Do logs avoid recording tokens and secrets?
- Are there tests for HS/RS confusion, `none`, wrong key type, wrong issuer/audience, malicious `jku`, and JWKS outage?
- Does the algorithm/key rotation process include overlap, monitoring, and rollback?

## 17. Recommended Standards References

- **JSON Web Signature (JWS) – RFC 7515:** protected headers, signatures, and JOSE algorithms.
- **JSON Web Algorithms (JWA) – RFC 7518:** algorithm names and key usage in JOSE.
- **JSON Web Token (JWT) – RFC 7519:** JWT structure and claims.
- **JSON Web Key (JWK) – RFC 7517:** key representation and `kty`, `kid`, `use`, `key_ops` attributes.
- **JSON Web Key Set (JWKS):** public key set published by an issuer for recipients to verify tokens.
- **JWT Profile for OAuth 2.0 Access Tokens – RFC 9068:** token type, claim, and JWT access token verification rules.
- **OpenID Connect Core 1.0:** ID token verification, issuer, audience, nonce, and OIDC rules.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** recommendations for protecting OAuth tokens and deployment configurations.

An algorithm allowlist turns JWT verification into a controlled policy rather than letting tokens dictate how the verifier behaves. Combining per-issuer/token-purpose allowlists, selecting the right key type from trusted JWKS, verifying signatures, and checking issuer/audience/type prevents common forms of algorithm confusion and token substitution. When verification cannot be performed using trusted configuration, the resource server must reject the token rather than relaxing checks.
