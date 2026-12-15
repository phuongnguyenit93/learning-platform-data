# Verifying Signatures or Authenticated Decryption with an Appropriate Library

## 1. Goal: Verifying Cryptographic Proof Properly

A JWT can be protected using **JSON Web Signature (JWS)** or **JSON Web Encryption (JWE)**. For JWS, the recipient must verify the signature or MAC over the exact signed data. For JWE, the recipient must execute the key management and content decryption procedure while verifying integrity via the authentication tag or authentication mechanism specified by the algorithm.

This is the core cryptographic step of token verification. Operations such as Base64URL decoding, JSON parsing, reading headers, extracting claims, or locating a key do not prove the token is valid. A result is trustworthy only when the JOSE library executes the exact verification/decryption operation under the policy-permitted algorithm using the right trusted key.

In practice, use **a maintained, standards-compliant JOSE/JWT library with clear verification APIs**. Never roll your own signature, MAC, encryption, padding, IV handling, or tag comparison algorithms. Subtle details such as signing input construction, RSA-PSS parameters, ECDSA signature formatting, tag validation, or authentication ordering can break the security boundary.

This content applies to Security - JSON Web Token (JWT) in general, independent of Java, Spring Security, or any specific platform.

## 2. Distinguishing Parse, Verify, and Decrypt

Three operations often appear side by side but have different meanings:

| Operation | What it does | What can be concluded |
| --- | --- | --- |
| **Parse/decode** | Reads Base64URL, JSON, JOSE header, or claims | Data can be interpreted as a structure; no proof of trust yet |
| **Verify JWS** | Checks the signature or MAC over the signing input using a suitable key | JWS content matches cryptographic proof of the key used |
| **Decrypt JWE** | Manages/establishes key, decrypts ciphertext, and verifies authentication tag | JWE content is integrity-protected under the mechanism and key used |

A library may return the payload right after parsing without verifying it. Never confuse APIs named **decode**, **parse**, **read**, or **getClaims** with APIs that have performed verify. Understand the API contract before using its output.

~~~text
raw JWT
  |
  +--> parse/decode ----------> untrusted header/claims
  |
  +--> verify JWS ------------> payload protected by signature/MAC
  |
  +--> decrypt JWE -----------> plaintext only after encryption protection is authenticated
~~~

Even when JWS verification or JWE decryption succeeds, you must still check issuer, audience, time, token type, and claims against policy. In particular, a JWE encrypted with the recipient's public key can be created by anyone knowing that public key; successful decryption does not automatically prove the content came from a specific issuer.

## 3. Selecting an Appropriate JOSE Library

The library is part of the security boundary. Before integrating, evaluate:

| Criterion | What to confirm |
| --- | --- |
| Standards compliance | Properly supports RFC 7515 (JWS), RFC 7516 (JWE), RFC 7517 (JWK), RFC 7518 (JWA), and required JWT profiles |
| Maintenance | Has a supported version, security fix history, and clear update process |
| Verification API | Clearly separates parse from verify/decrypt; does not return unverified claims as trusted results |
| Algorithm allowlist | Can explicitly configure permitted algorithms; does not blindly accept every alg in headers |
| Key management | Supports appropriate key types, checks metadata, and restricts key resolvers to trusted sources |
| Cryptographic handling | Uses vetted primitives; handles signing input, tags, padding, parameters, and constant-time comparisons properly |
| Error handling | Distinguishes syntax, key, signature, tag, and algorithm errors; does not fall back to weaker modes |
| Resource limits | Enforces or allows configuring limits on tokens, headers, payloads, depth, key counts, and processing time |
| Testing | Includes JOSE conformance tests, standard test vectors, and fault/anomalous input testability |

Do not choose a library simply because its API is short or convenient. Read documentation to verify:

- Which functions only parse and which actually verify signatures.
- Whether algorithms are configured by the application or freely inferred from headers.
- Which networks or key sources the key resolver can access.
- Whether claims are returned before verification succeeds.
- Whether JWE plaintext is exposed before the authentication tag is checked.
- Whether cryptographic errors could be caught and turned into a success result.

A standards-compliant library still requires proper configuration. Even a safe API called with a wide allowlist, wrong key source, or unsuitable default policy can produce insecure verification.

## 4. Preparing Input and Policy Before Calling the Library

Before executing cryptographic operations, the system must:

1. Identify the endpoint and validation policy from trusted context.
2. Retrieve issuer, audience, token profile, and algorithm allowlist from policy.
3. Retrieve the key source bound to the issuer; never take arbitrary JWKS URLs from the token.
4. Limit token size and per-segment sizes before parsing.
5. Check the serialization type matches what the endpoint accepts.
6. Parse the protected header strictly, rejecting duplicate JSON fields or wrong data types.
7. Match alg, typ, and crit against policy.
8. Select a key candidate compatible with the algorithm and intended usage.

For JWS, the verification key must be trusted independently of the token. For JWE, the decryption/key-management key must belong to the recipient or be provisioned under an authenticated contract. Never use **jku**, **x5u**, or embedded **jwk** keys in headers as automatic trust sources.

## 5. Verifying JWS Signatures

### 5.1. The Signing Input Is the Exact Data That Must Be Verified

In standard JWS Compact, the signing input is formed from two Base64URL-encoded segments:

~~~text
ASCII(
  BASE64URL(UTF8(protected-header))
  + "."
  + BASE64URL(payload)
)
~~~

The signature is computed over that exact signing input. The recipient must verify **the exact octets that were signed**, without parsing JSON and re-serializing it in a different format to construct a new string.

For example, two JSON objects can carry the same meaning yet differ in property order or whitespace:

~~~json
{"alg":"RS256","kid":"key-1"}
~~~

~~~json
{
  "kid": "key-1",
  "alg": "RS256"
}
~~~

These two representations do not produce the same Base64URL segment and therefore do not yield the same signing input. If the recipient parses and re-serializes, the signature may be checked over different bytes than the original message. Pass the original JWS string to the library to verify per specification.

Cases such as detached payloads or JWS JSON Serialization must be supported per a specific profile. Do not guess or stitch detached payloads onto a token unless the contract defines the exact procedure.

### 5.2. Verification Procedure

An asymmetric JWS flow typically includes:

1. Select policy and algorithm allowlist from endpoint/issuer.
2. Parse JWS Compact within limits.
3. Read the protected header to obtain alg and kid as untrusted data.
4. Select a compatible public key from the JWKS/key store bound to the issuer.
5. Check key type, metadata, and verify usage.
6. Call the library to verify the signature over the original signing input.
7. Only when verification succeeds, use the payload as input claims for subsequent checks.

For HMAC, the library must verify the MAC using a sufficiently strong shared secret. MAC comparison must be performed in a timing-safe (constant-time) manner. Never write standard byte-by-byte equality comparisons for signatures/MACs; use the cryptographic library's API.

### 5.3. A Valid Signature Has Limited Conclusion Scope

A valid signature proves the protected data matches the corresponding verification key. It does not by itself prove:

- That the key belongs to the issuer expected by the application, if the key source wasn't bound to the issuer.
- That the token is meant for the current API.
- That the token is still active or unrevoked.
- That the subject has access permissions for the resource.
- That the token is an access token rather than an ID token or another JWT type.

Therefore, JWS verification is only one step in the validation pipeline.

## 6. Common Mistakes When Verifying JWS

| Mistake | Consequence | Avoidance |
| --- | --- | --- |
| Only decoding payload and trusting claims | Forged subject, scope, role, or audience | Use claims only after verify succeeds |
| Re-serializing header/payload before verify | Verifying against a different signing input | Pass original token to JOSE library |
| Allowing all algs | Algorithm confusion or downgrade | Configure explicit allowlist |
| Accepting alg none in signature-required profiles | Bypassing signature proof | Reject unprotected algorithms |
| Using RSA public key as HMAC secret | Forging signatures via key misinterpretation | Bind algorithm to key type |
| Trying unbounded keys/algorithms | High CPU usage, error differences, wider attack surface | Bound candidates and algorithms |
| Comparing MAC/signature manually | Timing leaks or formatting bugs | Use library verify API |
| Catching errors and proceeding with payload | Fail-open | Every verify failure must result in rejection |

## 7. Authenticated Decryption of JWE

JWE Compact has five parts:

~~~text
BASE64URL(protected-header).
BASE64URL(encrypted-key).
BASE64URL(iv).
BASE64URL(ciphertext).
BASE64URL(authentication-tag)
~~~

JWE can use various key management methods and content encryption algorithms. The recipient must check the **alg/enc** pair against policy, select the right decryption or key-management key, and let the library execute the full procedure.

### 7.1. Processing Steps

1. Select JWE policy from trusted context.
2. Parse JWE Compact or profile-permitted serialization accurately; bound per-part sizes.
3. Match alg and enc against the allowlist; reject unsupported or disallowed algorithms.
4. Select the decryption/key-management key of the right type and usage.
5. Validate algorithm-specific parameters such as encrypted key, IV, authentication tag, and protected header.
6. Call the library to perform key management, decrypt ciphertext, and verify the authentication tag.
7. Use plaintext only after authentication succeeds completely.
8. If plaintext is a nested JWT, proceed to verify the inner layer per the defined profile.

Never decrypt ciphertext manually and process plaintext before verifying the tag. With authenticated encryption, the authentication tag is essential to verification; unauthenticated plaintext must never reach claims parsers, loggers, business logic, or any other component.

### 7.2. Do Not Expose Plaintext When the Tag Is Invalid

When the authentication tag is invalid, the library must return an authentication error and provide no usable plaintext. The application must not:

- Process partial plaintext before checking the tag.
- Log plaintext for diagnostics when decryption fails.
- Publicly distinguish in excessive detail between padding, tag, key, or ciphertext errors if doing so creates an oracle.
- Try another algorithm or out-of-policy key simply because the first decryption failed.

For JWE using AES-GCM, tag verification is part of authenticated decryption. For other JOSE configurations, such as CBC-HMAC combinations, follow the exact ordering and verification rules specified by the standard; the simplest and safest approach is to let the JOSE library execute the chosen algorithm in full.

### 7.3. Successful Decryption Does Not Always Authenticate the Issuer

When encrypting with the recipient's public key, anyone knowing the public key can create a JWE addressed to the recipient. Thus, a valid authentication tag proves the content was protected under the encryption key/model, but does not by itself prove who issued the JWT.

If proof of issuer is required, use a nested JWT: the issuer signs a JWS with its private key, and that content is encrypted as a JWE for the recipient. The recipient decrypts the JWE layer and then verifies the inner JWS signature per issuer/key policy. Nested ordering and structure must be defined beforehand.

## 8. Nested JWT: Verifying Each Layer Properly

A token may combine signature and encryption:

~~~mermaid
flowchart TD
    A["Receive outer JWE"] --> B["Check alg/enc and select recipient key"]
    B --> C["Authenticated decryption"]
    C --> D{"Tag valid?"}
    D -- "No" --> X["Reject, discard plaintext"]
    D -- "Yes" --> E["Obtain inner JWS"]
    E --> F["Select issuer policy and verification key"]
    F --> G["Verify JWS signature"]
    G --> H{"Signature valid?"}
    H -- "No" --> X
    H -- "Yes" --> I["Validate claims and token profile"]
    I --> J["Produce verified result"]
~~~

Actual ordering depends on the nested structure and profile. A signed-then-encrypted JWT (JWS inside JWE) usually requires decrypting the outer layer first, then verifying the inner JWS. The **cty** field may indicate nested content, yet remains a header value that must match policy.

Each layer requires:

- Proper serialization and token type.
- Its own algorithm allowlist.
- Right issuer/recipient key source.
- Signature verification or authenticated decryption.
- Limits on layer count, size, and processing time.
- Claims validation per contract.

Never let a nested token dynamically spawn unbounded extra layers or alter the inner layer's issuer policy.

## 9. Using Library APIs Safely

Function names vary across libraries, but integration rules can be standardized:

| Requirement | Expected behavior from library/API |
| --- | --- |
| Verify JWS | Accepts original token, allowed algorithms, and compatible key; returns explicit verification result |
| Parse header | Returns untrusted data only; does not automatically establish trust or fetch header URLs |
| Key resolver | Looks up only in configured key sources; limits candidates and network actions |
| Decrypt JWE | Returns plaintext only after authentication tag succeeds |
| Algorithm policy | Locks permitted algorithms; does not rely purely on token's alg |
| Claims | Provides verified claims or clearly distinguishes unverified outputs |
| Failure | Returns errors on bad signature/tag/key/algorithm; never returns an "approximate" result |

### 9.1. JWS Verification Pseudocode

~~~text
function validateSignedJwt(rawToken, trustedPolicy):
    require byteLength(rawToken) <= trustedPolicy.maxTokenBytes
    parsed = joseLibrary.parseJwsStrict(rawToken)

    header = parsed.protectedHeader
    require header.alg in trustedPolicy.allowedSignatureAlgorithms
    require header.crit contains only supported critical parameters

    key = trustedPolicy.trustedKeyResolver.resolve(
        issuer = trustedPolicy.issuer,
        kid = header.kid,
        algorithm = header.alg
    )
    require key is compatible with header.alg
    require key is permitted for signature verification

    verified = joseLibrary.verifyJws(
        originalCompactToken = rawToken,
        key = key,
        allowedAlgorithms = trustedPolicy.allowedSignatureAlgorithms
    )
    require verified.success

    claims = verified.payload
    require validateIssuerAudienceTimeAndProfile(claims, header, trustedPolicy)
    return ValidatedTokenContext(claims, trustedPolicy.id)
~~~

### 9.2. JWE Authenticated Decryption Pseudocode

~~~text
function validateEncryptedJwt(rawToken, trustedPolicy):
    require byteLength(rawToken) <= trustedPolicy.maxTokenBytes
    parsed = joseLibrary.parseJweStrict(rawToken)

    header = parsed.protectedHeader
    require header.alg in trustedPolicy.allowedKeyManagementAlgorithms
    require header.enc in trustedPolicy.allowedContentEncryptionAlgorithms
    require criticalHeadersAreSupported(header, trustedPolicy)

    key = trustedPolicy.decryptionKeyResolver.resolve(
        issuerOrRecipient = trustedPolicy.recipientContext,
        kid = header.kid,
        algorithm = header.alg
    )
    require key is compatible with header.alg and header.enc

    plaintext = joseLibrary.authenticatedDecryptJwe(
        originalCompactToken = rawToken,
        key = key,
        allowedKeyManagementAlgorithms = trustedPolicy.allowedKeyManagementAlgorithms,
        allowedContentEncryptionAlgorithms = trustedPolicy.allowedContentEncryptionAlgorithms
    )
    require plaintext.authenticationSucceeded
    require byteLength(plaintext.bytes) <= trustedPolicy.maxPlaintextBytes

    return validateInnerContentOrNestedJwt(plaintext.bytes, trustedPolicy)
~~~

This pseudocode describes the desired contract, not any specific library's API. If a library provides no way to configure an allowlist or fails to ensure plaintext is released only after tag verification, choose another library or build an integration layer that enforces those guarantees.

## 10. Error Handling and Fail Closed

Any error related to cryptographic verification must cause token rejection. Common error categories:

| Error group | Example | Outcome |
| --- | --- | --- |
| Syntax | Wrong part count, invalid Base64URL/JSON | Reject |
| Policy | alg or enc outside allowlist, unsuitable typ | Reject |
| Key | kid not found, wrong key type, weak key | Reject |
| JWS | Invalid signature/MAC | Reject |
| JWE | Bad tag, corrupted ciphertext, decryption failure | Reject and discard plaintext |
| Claims | Invalid issuer, audience, exp, nbf, or profile | Reject |
| Infrastructure | JWKS timeout, key store failure, HSM unavailable | Reject per policy; never skip verify |

External responses should suffice for the client to know credentials are invalid without disclosing details enabling key probing or oracle attacks. Internal logs can record standardized reason codes, policy ID, and request ID; never log tokens, secrets, private keys, or sensitive plaintext.

Never write logic like:

~~~text
try:
    verify(token)
catch error:
    return decodedPayload
~~~

This is **fail open**: every verification error gets turned into a success. The right behavior is to halt and reject whenever any mandatory step fails.

## 11. Testing the Library and Cryptographic Integration

Do not test only a valid token. Verify that the library and configuration properly reject malformed inputs:

| Group | Test cases |
| --- | --- |
| Basic JWS | Valid signature, invalid signature, modified payload/header, signing input altered by one byte |
| Algorithms | alg outside allowlist, none, HS/RS confusion, wrong RSA-PSS parameters |
| Keys | Missing kid, wrong-issuer key, wrong kty, wrong EC curve, undersized RSA, undersized HMAC secret |
| Representation | Invalid Base64URL, duplicate JSON member, wrong part count, anomalous whitespace |
| JWE | Modified ciphertext, invalid IV/tag, wrong key, alg/enc outside allowlist, oversized plaintext |
| Nested JWT | Valid JWE with invalid inner JWS, excessive nesting depth, wrong token profile |
| Library errors | Exceptions/timeouts, provider errors, unavailable key resolver, HSM failure |
| Non-leakage | Bad tag yields no plaintext, logs contain no tokens/secrets, responses create no oracle |
| Interoperability | Standard JOSE test vectors, tokens from real issuer, rotation and multiple key versions |

Use RFC test vectors and the library's conformance test suite. Fuzz parsers and check for differences across library versions. On every cryptographic library upgrade, rerun critical security tests and review changes to default algorithm settings.

## 12. Operational Observability

Metrics to monitor:

- JWS verification success/failure rates by policy and issuer.
- JWE decryption success/failure rates, especially authentication tag errors.
- Out-of-allowlist algorithm, unfound key, or metadata mismatch error counts.
- Verify/decrypt latency, CPU usage, and cryptographic operation counts.
- JWKS refresh counts, key resolver errors, and HSM/secret store status.
- Nested token counts and resource consumption by layer count.

Never log full tokens, signatures, plaintext, HMAC secrets, or private keys. Avoid logging full payloads/claims as they may contain personal data or access rights. Use error codes, policy ID, and request ID for tracing.

## 13. Library Integration Checklist

1. [ ] The JOSE/JWT library is maintained, standards-compliant, and receives security updates.
2. [ ] Parse/decode is cleanly separated from verify/decrypt.
3. [ ] JWS is verified over the original signing input; JSON is never re-serialized.
4. [ ] Algorithm allowlist is configured from trusted policy; token alg is not blindly trusted.
5. [ ] Key resolver uses only key sources bound to issuer/recipient and limits candidates.
6. [ ] Verification uses right key type, metadata, and key usage.
7. [ ] HMAC/signatures/tags are handled via safe crypto APIs; no custom comparisons or algorithms.
8. [ ] JWE checks alg/enc pair and never exposes plaintext before the tag verifies.
9. [ ] Nested JWTs have clear verification order, profiles, and layer limits.
10. [ ] Cryptographic, key, and infrastructure errors all fail closed.
11. [ ] Claims are used only after verify/decrypt succeeds and validation policy passes.
12. [ ] Test vectors, negative tests, upgrade tests, and non-leaking logs are in place.

## 14. Reference Standards

- **RFC 7515 — JSON Web Signature (JWS):** signing input, signatures, and JWS verification flow.
- **RFC 7516 — JSON Web Encryption (JWE):** key management, content encryption, authentication tags, and decryption.
- **RFC 7517 — JSON Web Key (JWK):** key representation and key metadata.
- **RFC 7518 — JSON Web Algorithms (JWA):** JOSE cryptographic algorithms and parameters.
- **RFC 7519 — JSON Web Token (JWT):** JWT Claims Set and token structure.
- **RFC 8725 — JSON Web Token Best Current Practices:** JWT verification practices, algorithms, issuer, audience, and token confusion.
- **RFC 7797 — JWS Unencoded Payload Option:** special rules for unencoded payloads in JWS.

**Core principle:** Parse only reads data; JWS verify checks the signature/MAC over the exact signing input; JWE authenticated decrypt may release plaintext only after tag verification succeeds. Delegate cryptographic operations to an appropriate JOSE library, configure algorithms and keys via trusted policy, and then validate claims before accepting the token.
