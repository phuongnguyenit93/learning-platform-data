# Never Write Custom Cryptographic Algorithms or Signature Verifiers

## 1. Why Should You Not Hand-Roll Cryptography for JWT?

JWTs are commonly used as credentials in authentication and authorization systems. A minor flaw in signature verification, header interpretation, key handling, or claim validation can cause a system to accept forged tokens, wrong-purpose tokens, or expired tokens.

Cryptographic algorithms such as RSA, ECDSA, HMAC, EdDSA, and authenticated encryption modes have specifications with subtle implementation details that are easy to get wrong. JOSE adds rules for data representation, serialization, algorithms, keys, headers, and binding components together. JWT adds further rules for claims and usage profiles.

Therefore, never write your own:

- Hash, MAC, digital signature, or encryption algorithms.
- RSA/ECDSA/EdDSA verification via custom arithmetic operations.
- MAC/signature comparison functions in a way that can leak timing.
- Custom JOSE/JWS/JWE parsers and verifiers for production.
- Custom signing-input reconstruction or signature format conversions.
- Homegrown key management, JWKS, or rotation logic when vetted libraries/infrastructure exist.

Use maintained, tested cryptographic libraries and JOSE/JWT libraries that support the required profiles and are configured according to your application policy. A library reduces implementation bugs; it does not decide which issuers are trusted, which audiences are permitted, which algorithms are accepted, or which permissions are granted.

This content belongs to the Security - JSON Web Token (JWT) module, Library Integration chapter. The scope is general JWT/JOSE security, independent of Java, Spring Security, or any specific programming language.

## 2. Distinguishing Three Layers Requiring the Right Tools

A secure JWT implementation typically has at least three layers:

| Layer | Responsibility | Appropriate Tool |
| --- | --- | --- |
| Cryptographic primitives | Hashing, MAC, signatures, authenticated encryption, random number generation | Vetted cryptographic library or crypto provider |
| JOSE/JWT | Serialization, Base64URL, JWS, JWE, JWK, headers, signing input, algorithms, and conversion rules | Maintained JOSE/JWT library |
| Application policy | Issuer, audience, token profile, timestamps, required claims, revocation, authorization | Application configuration and policy logic built on library output |

Do not confuse a primitive library with a JOSE library. A crypto API may provide SHA-256 or RSA verify functions without understanding how JWT constructs signing input, how ECDSA signatures are represented in JWS, how protected headers are processed, or how token profiles are validated.

Conversely, a JWT library invokes an underlying crypto provider to execute algorithms. Applications should use the JOSE/JWT library's high-level APIs to parse, verify, or decrypt tokens rather than stitching primitives together into a custom validator.

## 3. Bugs That Commonly Appear in Hand-Rolled Verifiers

### 3.1. Verifying the Wrong Signing Input

In JWS Compact Serialization, the signature is computed over a signing input of the form:

~~~text
BASE64URL(UTF8(protected-header))
.
BASE64URL(payload)
~~~

This is an exact byte sequence per serialization. Never parse the JSON and re-serialize the header or payload in a custom way before verifying. Whitespace, property order, escaping, encoding, or number formatting can alter the byte sequence.

A custom validator might verify over a reconstructed string instead of the original signing input, leading to cross-implementation mismatches or bypassing signed data.

### 3.2. Incorrect Signature Representation Rules

Some cryptographic APIs and JOSE use different signature representations. For example, ECDSA in JWS uses a fixed-length concatenation of `R` and `S` matching the curve length; some traditional crypto APIs use an ASN.1 DER sequence. Incorrect length, padding, or endianness conversions can break verification or introduce security flaws.

RSA-PSS also involves parameters such as hash, MGF1, and salt length that must match the profile. Selecting a generic "RSA verify" operation is insufficient to validate all RSA algorithms in JOSE.

An appropriate JOSE library handles conversions and parameters according to the selected algorithm.

### 3.3. Algorithm Confusion

The `alg` header sent by the token is untrusted data. If a validator lets the token dictate the algorithm or switch between HMAC and asymmetric signatures, an attacker can exploit how the system interprets keys.

For example, a public key meant for RSA verification may be misused as an HMAC secret if the application fails to bind key type to algorithm. Some configurations also inadvertently allow unsigned algorithms or out-of-policy algorithms.

Defense:

- Select the algorithm allowlist from the endpoint's trusted configuration.
- Never take the algorithm list from the token.
- Bind algorithms to key type, key usage, and issuer.
- Never reuse the same key across incompatible purposes.
- Reject unconfigured algorithms, even if supported by the library.

### 3.4. Header/Claim Parsing and Interpretation Flaws

Hand-rolled parsers often mishandle:

- Duplicate JSON members.
- Invalid data types, such as `exp` as a string instead of a `NumericDate`.
- Malformed Base64URL or invalid padding.
- Unsupported `crit` headers.
- Confusing protected and unprotected headers.
- Nested serialization or nested JWTs.
- Oversized, overly deep, or CPU/memory-exhausting tokens.

Different implementations may interpret the exact same input differently. Attackers can exploit inconsistencies between a gateway, a library, and downstream services.

### 3.5. Timing and Cryptographic Comparisons

Comparing MACs or authentication data using ordinary string comparison can leak information via response timing if comparison stops at the first differing byte. Cryptographic primitives and dedicated libraries typically provide constant-time comparison APIs where needed.

Never write a custom constant-time function based on guesswork. Use documented APIs from the crypto library or JOSE library; keep in mind that compilers, runtimes, and execution environments can affect timing characteristics.

## 4. Using Libraries at the Proper Boundary

An application typically combines:

1. A JOSE/JWT library to parse and verify JWS, decrypt JWE, and handle JWK and serialization.
2. A crypto provider or KMS/HSM to perform key operations where appropriate.
3. A policy validator to decide whether the token fits the endpoint and business rules.

~~~mermaid
flowchart TD
    A["Receive raw JWT"] --> B["Endpoint selects trusted validation policy"]
    B --> C["JOSE/JWT library: bounded parse"]
    C --> D["Key resolver: fetch key from trust configuration"]
    D --> E["JOSE/JWT library + crypto provider"]
    E --> F["Verify JWS or authenticated decrypt JWE"]
    F --> G{"Cryptographic evidence valid?"}
    G -- "No" --> X["Reject"]
    G -- "Yes" --> H["Policy checks typ, iss, aud, time, and claims"]
    H --> I["Check revocation, binding, and replay if required"]
    I --> J{"All checks pass?"}
    J -- "No" --> X
    J -- "Yes" --> K["Create validated token context"]
    K --> L["Authorization by action and resource"]
~~~

The library is responsible for handling JOSE and primitives per specification. The application is responsible for choosing policies, trusted key sources, token profiles, audiences, required claims, state checks, and authorization.

Never skip policy checks simply because the library returned "signature valid." Signature verification is only one step in the pipeline.

## 5. Criteria for Selecting a JOSE/JWT Library

Do not pick a library simply because it exposes a JWT parse API or appears frequently in tutorials. Evaluate technical capabilities, maintenance quality, and profile fit.

| Criterion | What to Check |
| --- | --- |
| Protocol standards | Proper support for RFC 7515, 7516, 7517, 7518, 7519, and needed application profiles |
| Algorithms | Allowlist support, required algorithms, and key-type binding |
| Serialization | Proper handling of Compact/JSON Serializations used by the system |
| JWS/JWE | Verify, sign, decrypt, and authenticated encryption per profile |
| JWK/JWKS | Parsing, key filtering, `key use`, `key_ops`, `kid`, and rotation |
| Claims validation | Supports or enables checking `iss`, `aud`, `exp`, `nbf`, `iat`, and profile claims |
| Explicit typing | Can enforce `typ`/token profile and separate validation rules |
| Nested JWT | Handles nested JWS/JWE if genuinely required by the system |
| Error handling | Categorizes technical failures without leaking tokens or secrets |
| Documentation | Secure configuration guidance, complete examples, and documented limits |
| Testing | Test vectors, interoperability tests, negative tests, and appropriate fuzzing |
| Maintenance | Active releases, changelogs, vulnerability handling, and active maintainers |
| Dependencies | Transparent dependency tree, license, release source, and update process |

### 5.1. Checking Maintenance Status

Before selecting, check:

- Current stable version and release cadence.
- Most recent security update.
- How the project discloses and patches CVEs.
- Which algorithms or profiles are deprecated.
- Compatibility with runtime versions and crypto providers supported by your system.
- Open issues involving parsing, key resolution, JWE, or algorithm confusion.

You cannot conclude a library is safe merely because it has high downloads, many stars, or adoption in a large project. Nor should you automatically treat an older library as vulnerable; inspect exact versions, advisories, and configuration details.

### 5.2. Prefer Libraries with Explicit Policy APIs

A well-designed API lets the application configure explicitly:

- Permitted algorithms.
- Expected issuer and audience.
- Trusted key source.
- Token type/profile.
- Mandatory claims and time rules.
- Size and serialization limits.
- Key rotation and error handling.

Avoid APIs with overly permissive defaults that accept any algorithm, fetch keys from headers, or infer issuers from tokens without a trust configuration.

## 6. Secure Configuration Before Verification

Validation policy must come from the endpoint or trusted configuration, never from an unverified token.

Conceptual configuration example:

~~~yaml
jwtValidation:
  profile: oauth-access-token
  trustedIssuer: https://identity.example.org/
  expectedAudience: https://api.example.org/invoices
  allowedAlgorithms:
    - RS256
    - ES256
  requiredClaims:
    - iss
    - sub
    - aud
    - exp
  maxTokenBytes: 16384
  clockSkewSeconds: 60
  requireExplicitTokenType: true
  checkRevocation: true
~~~

This is an illustrative configuration, not a standard schema. Algorithms and clock skew must be chosen according to policy, threat model, and profile; never copy verbatim into production.

### 6.1. Algorithm Allowlist

The algorithm list is configured separately per token profile. For instance, an API verifying Access Tokens signed with RS256 or ES256 must not automatically accept HS256, `none`, or other algorithms simply because the library supports them.

Do not share one broad allowlist across all token types. Client assertions, ID Tokens, Access Tokens, and DPoP proofs can have different requirements.

### 6.2. Key Type and Key Usage

Keys must match the algorithm and intended purpose:

- HMAC uses a symmetric secret; the verifier can also generate MACs.
- RSA/EC/OKP typically use asymmetric key pairs per corresponding algorithm.
- Public keys are used only in permitted roles.
- JWK `use`/`key_ops` and algorithms must align with policy.
- Never use encryption keys as signing keys or vice versa unless allowed by profile.

### 6.3. Input Limits

Before and during token parsing, enforce limits on:

- Maximum token size.
- Header and payload sizes.
- Nested serialization depth.
- Number of recipients or keys attempted.
- JWKS fetch duration and network timeouts.
- Number of key refreshes on non-existent `kid`.

Limits must accommodate valid system tokens while preventing malformed tokens from exhausting resources.

## 7. Key Resolver and JWKS: Never Trust Token-Declared Key Sources

The JOSE header may contain `kid` to hint at the appropriate key. However, `kid` is not proof that the key belongs to a trusted issuer. The key resolver must be bound to a known issuer and trust configuration.

Proper flow:

1. The endpoint selects a trusted issuer from policy.
2. The resolver obtains the key set from a configured JWKS URI or verified internal key source.
3. The unverified `kid` header is used solely to find a candidate within that key set.
4. The resolver checks key type, `use`, `key_ops`, algorithm, and status.
5. The JOSE library verifies using the matching key.
6. After verification, the application confirms `iss` matches the issuer policy.

Never fetch keys from arbitrary `jku` or `x5u` URLs in an unverified token. Fetching attacker-controlled URLs can lead to SSRF, internal network probing, or trusting forged key sources.

### 7.1. Handling Non-Existent `kid`

When a `kid` is not found:

- Refresh JWKS once per defined cache/refresh policy.
- Enforce timeouts and fetch rate limits.
- Never fetch URLs supplied by the token.
- Never try every key across every issuer in the system.
- If still no matching key exists, reject the token.

Never allow requests with random `kid` values to trigger unbounded JWKS fetches, which can be abused to overload the service.

### 7.2. Rotation and Caching

The issuer may begin issuing tokens with a new key while the Resource Server still caches the old JWKS. Establish a procedure:

- Publish the new key prior to use when protocol/infrastructure permits.
- Support overlap during the transition window.
- Maintain caches with explicit TTL and refresh policies.
- Handle new `kid` values in a bounded manner.
- Retire old keys once tokens signed by them are no longer accepted.
- Maintain emergency procedures for compromised keys.

Never retain old keys indefinitely just for compatibility. Conversely, never delete old keys prematurely while valid unexpired tokens still require verification.

## 8. Verifying JWS and Decrypting JWE via the Library

### 8.1. JWS

For JWS, use the JOSE/JWT library's verify API. Pass in:

- The original raw token.
- A key resolver or key belonging to the trust configuration.
- The algorithm allowlist.
- Serialization and profile rules.

Once the library reports a valid signature, proceed to validate issuer, audience, timestamps, token type, and required claims. Never parse the payload separately and bypass the library's parser/validator output.

### 8.2. JWE

For JWE, use the library's decrypt/authenticated-decrypt API. Configure `alg` and `enc` allowlists, recipient keys, size limits, and profile.

Consume plaintext only after the authentication tag verifies successfully. If the JWE wraps a nested JWS, continue verifying the inner JWS against the trusted issuer and profile. Successful decryption does not itself prove the issuer minted the token if the encryption model lacks sender authentication.

### 8.3. Nested JWT

For sign-then-encrypt structures:

1. Verify the JWE header and policy.
2. Decrypt the JWE with the recipient key.
3. Process the inner payload only after authenticated decryption.
4. Verify the JWS with the trusted issuer key.
5. Validate claims and profile of the inner JWT.

Never skip the inner signature layer simply because the outer encryption layer is valid. Nor should you accept deep or complex nested structures outside the defined profile.

## 9. Never Let the Library Decide Business Policy

A library can verify signatures and assist with claim checks, yet the application must still determine:

- Which issuers are trusted.
- Which audience matches the endpoint.
- Which token type/profile is accepted.
- Which claims are mandatory and their semantics.
- Clock skew and maximum lifetime.
- Whether revocation, `jti`, session, or sender binding checks are needed.
- Which scopes/permissions authorize a specific action.

For instance, an API may successfully verify a signature yet still reject the token because:

- `aud` targets another API.
- `iss` is absent from the trust configuration.
- `typ` does not match the Access Token profile.
- `exp` has passed or `nbf` is in the future.
- The token is revoked.
- Tenant/client bindings mismatch.
- Scopes are insufficient for the operation.

Do not collapse everything into a single "valid" boolean if downstream logic needs to know which conditions were verified. Better to build a validated token context only after every mandatory check passes.

## 10. Handling Errors Safely

Library failures can include malformed syntax, unsupported algorithms, invalid signatures, missing keys, expired tokens, issuer/audience mismatches, JWE authentication failures, or JWKS fetch errors.

At the external boundary, responses must remain generic enough not to leak:

- Whether a token exists in the system.
- Which `kid`s are trusted.
- Which keys were attempted.
- Which specific payload fields succeeded or failed.
- Internal crypto provider details.
- Raw tokens, claims, or secrets.

Internal logs may capture normalized error codes, request IDs, issuer policy IDs, endpoints, processing duration, and failure categories. Never log Authorization headers, raw JWTs, private keys, or sensitive plaintext claims.

Never convert technical errors into success:

| Error | Behavior |
| --- | --- |
| Token parse failure | Reject |
| Algorithm outside allowlist | Reject |
| Trusted key not found | Reject |
| Invalid signature | Reject |
| Invalid JWE authentication tag | Reject |
| Wrong issuer/audience/profile | Reject |
| Required JWKS or revocation store unavailable | Apply defined failure policy; never assume token is valid |

## 11. Policy-Driven Library Integration Pseudocode

~~~text
function validateIncomingJwt(rawToken, endpoint):
    policy = trustedPolicyRegistry.forEndpoint(endpoint)
    require policy exists

    require byteLength(rawToken) <= policy.maxTokenBytes

    parsedHeader = joseLibrary.parseProtectedHeaderWithinLimits(rawToken)
    require parsedHeader.alg in policy.allowedAlgorithms

    key = trustedKeyResolver.resolve(
        issuer = policy.trustedIssuer,
        kid = parsedHeader.kid,
        algorithm = parsedHeader.alg
    )
    require key exists
    require key.type and key.use are compatible with policy

    cryptographicResult = joseLibrary.verifyOrDecrypt(
        rawToken,
        key,
        allowedAlgorithms = policy.allowedAlgorithms,
        allowedEncryptionMethods = policy.allowedEncryptionMethods
    )
    require cryptographicResult is successful

    claims = cryptographicResult.verifiedClaims
    require validateTokenProfile(claims, parsedHeader, policy)
    require claims.iss exactly equals policy.trustedIssuer
    require validateAudience(claims.aud, policy.expectedAudience)
    require validateTimeClaims(claims, policy.clockPolicy)
    require validateRequiredClaimsAndTypes(claims, policy)

    if policy.checkRevocation:
        require revocationCheckIsAvailable
        require not isRevoked(claims, policy)

    if policy.requireSenderConstraint:
        require validateProofOfPossession(claims, endpoint.request)

    return createImmutableValidatedTokenContext(claims, policy)
~~~

This is language-independent pseudocode. Function names describe responsibility boundaries, not a specific library API. For JWE, `verifyOrDecrypt` must return plaintext only after authenticated decryption; for nested JWTs, every layer must be verified per policy.

## 12. Testing Libraries and Integrations

Do not test only a single valid token. The test suite must prove the validator rejects invalid cases and prevents profile confusion.

| Category | Test Cases | Expected Result |
| --- | --- | --- |
| Positive vectors | Valid tokens for every allowed algorithm | Verification succeeds |
| Negative signature | Altered payload or signature | Reject |
| Algorithm | `none`, out-of-allowlist algorithm, `alg`/key mismatch | Reject |
| Key type | HMAC secret used as public key or vice versa | Reject |
| ECDSA | Signature with wrong encoding/length | Reject safely |
| RSA-PSS | Wrong hash/MGF1/salt parameter | Reject |
| Parsing | Duplicate JSON member, malformed Base64URL, mistyped claim | Reject per parser/profile policy |
| Header | Unsupported `crit`, unknown `kid`, untrusted `jku`/`x5u` | Reject; no arbitrary fetches |
| JWE | Tampered ciphertext/tag, out-of-allowlist `alg`/`enc` | Decryption fails |
| Nested | Valid JWE wrapping invalid inner JWS | Reject entire token |
| Claims | Wrong `iss`, `aud`, `exp`, `nbf`, `typ`, or missing required claim | Reject |
| Key rotation | Tokens with new/old keys during overlap | Behave per rotation policy |
| JWKS outage | Timeout or endpoint error | Proper failure mode, no verification bypass |
| Resource limits | Oversized or overly deeply nested token | Rejected before excessive resource consumption |
| Interoperability | Tokens generated by an independent implementation | Consistent outcomes per RFC/profile |
| Regression | Library update | All negative and positive tests continue passing |

### 12.1. Using Test Vectors and Interoperability Testing

Standard test vectors confirm algorithm and serialization implementations. Interoperability tests with an independent implementation uncover library-specific assumptions.

Never test only tokens created by your own application and verified by the same library. Both sides can share the exact same bug and still pass.

### 12.2. Fuzzing and Parser Testing

JOSE parsers are an attack surface. If the library supports fuzzing or publishes fuzzing results, review them. At the integration level, fuzz malformed inputs in test environments to verify:

- No crashes or hangs.
- No unbounded CPU/memory usage.
- No arbitrary URL fetches.
- No partial authentication contexts created.
- No token or secret leakage in errors.

Never run fuzzing directly against production.

## 13. Dependency Management and Security Updates

Cryptographic and JOSE libraries sit on the system's authentication path. A parser or algorithm flaw can directly affect every API using it.

Management workflow:

1. Pin evaluated dependency versions.
2. Monitor security advisories and CVEs for both the library and crypto provider.
3. Apply security patches within organizational SLAs.
4. Read release notes for changes to default algorithms, parsers, or validation.
5. Re-run positive/negative/interoperability tests prior to release.
6. Maintain a safe rollback plan if an update breaks interoperability.
7. Inspect transitive dependencies and package distribution sources.

Never auto-upgrade every release straight to production without testing. Equally, never delay critical security patches indefinitely out of fear of minor changes. Establish clear severity assessment and remediation timelines.

### 13.1. Supply-Chain Security

Verify:

- Does the package originate from the official publisher/repository?
- Do artifacts include release checksums or signatures when provided by the project?
- Does the dependency tree contain unnecessary or unmaintained packages?
- Are licenses compatible?
- Are builds reproducible or provenance-verified to the degree required by the organization?
- Are safeguards in place to detect counterfeit packages or dependency confusion?

Never install a library from an unknown mirror or lookalike package name merely because it appears first in search results.

## 14. Common Integration Pitfalls

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Hand-rolling RSA/ECDSA/HMAC | Algorithm, encoding, and timing bugs | Use vetted crypto libraries |
| Using crypto primitives to manually assemble JOSE | Wrong signing input, serialization, or key handling | Use high-level JOSE/JWT libraries |
| Trusting `alg` from header | Algorithm confusion | Allowlist from trusted policy |
| Using one key across all algorithms | Key confusion and expanded blast radius | Bind key type/use/algorithm |
| Re-serializing JSON before verifying | Verifying a different byte sequence | Verify original signing input via library |
| Checking only signature | Tokens with wrong issuer/audience/profile accepted | Separate claims and profile validation |
| Trusting arbitrary `kid`/`jku`/`x5u` | Key substitution or SSRF | Resolver bound to trust configuration |
| Skipping JWE authentication tag | Tampered plaintext accepted | Use authenticated decrypt APIs |
| Logging raw tokens during debugging | Bearer credential leakage | Redact tokens and log error codes |
| Using unmaintained libraries | Missing patches and compatibility bugs | Evaluate maintenance and advisories |
| Using overly broad defaults | Unintended algorithms or token profiles accepted | Configure explicit policies |
| Skipping negative tests | Failure to catch validator accepting bad tokens | Test vectors and regression suites |

## 15. Implementation Checklist

1. [ ] Never write custom cryptographic primitives or signature algorithms.
2. [ ] Use a maintained JOSE/JWT library for serialization, parsing, verification, and decryption.
3. [ ] Separate crypto provider, JOSE library, and application validation policy.
4. [ ] Select the library based on required RFCs/profiles, maintenance, documentation, tests, and advisories.
5. [ ] Derive policies from trusted endpoint/configuration, never from unverified tokens.
6. [ ] Maintain a separate algorithm allowlist per token profile.
7. [ ] Bind key type, key usage, `key_ops`, and algorithm.
8. [ ] Enforce limits on size, nesting depth, processing time, and JWKS fetch counts.
9. [ ] Key resolver uses only configured trust stores/JWKS URIs; never fetches arbitrary `jku`/`x5u`.
10. [ ] Bound `kid` handling, JWKS caching, rotation, and emergency key revocation.
11. [ ] Verify JWS over original signing input; consume JWE plaintext only after authenticated decryption.
12. [ ] Fully verify every layer of nested JWTs.
13. [ ] Validate issuer, audience, `typ`/profile, timestamps, and required claims after cryptographic verification.
14. [ ] Enforce revocation, replay, binding, and authorization checks per policy.
15. [ ] Never log tokens, secrets, or sensitive plaintext claims.
16. [ ] Maintain positive, negative, test vector, interoperability, and regression tests.
17. [ ] Monitor CVEs/advisories, update dependencies, and verify supply-chain integrity.

## 16. Related Standards

- **RFC 7515 — JSON Web Signature (JWS):** signing input, protected headers, and signature verification.
- **RFC 7516 — JSON Web Encryption (JWE):** encryption and authenticated decryption.
- **RFC 7517 — JSON Web Key (JWK):** key representation and JWKS.
- **RFC 7518 — JSON Web Algorithms (JWA):** JOSE algorithms and representation rules.
- **RFC 7519 — JSON Web Token (JWT):** JWT structure and claims.
- **RFC 8725 — JSON Web Token Best Current Practices:** algorithm verification, issuer/audience validation, explicit typing, and preventing token confusion.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** Access Token profile and Resource Server validation.
- **RFC 8037 — CFRG Elliptic Curve Diffie-Hellman (ECDH) and Signatures in JOSE:** OKP/EdDSA algorithms in JOSE.

**Key principle:** Use vetted libraries for primitives and JOSE/JWT processing; never stitch cryptographic operations into a hand-rolled validator. Once the library successfully verifies a signature or decrypts content, the application must still enforce trust policies covering issuer, audience, token profile, timestamps, state, and permissions. A solid library reduces implementation bugs, while proper configuration determines which tokens are accepted.
