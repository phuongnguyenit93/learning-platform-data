# Preventing Decode APIs from Being Used as Authentication Proof

## 1. Being Able to Read a JWT Does Not Mean It Is Authenticated

A JSON Web Token (JWT) typically consists of three dot-separated parts:

~~~text
BASE64URL(protected-header)
.
BASE64URL(payload)
.
BASE64URL(signature)
~~~

In JWS Compact Serialization, the header and payload are Base64URL-encoded. This is a transport encoding, not a confidentiality encryption mechanism. Anyone possessing the token can decode the first two parts and read the JSON without the signing key.

Consequently, a library can return subject, role, scope, issuer, or expiration after decoding a token, even when:

- The signature is tampered with or completely invalid.
- The token was signed by an untrusted issuer.
- The token is intended for another API.
- The token has expired or is not yet valid.
- The token belongs to another type, such as an ID Token instead of an access token.
- The claims violate the API's contract.

If an application takes claims from a `decode` result and uses them to log users in, grant permissions, or establish identity, it turns sender-controlled input into trusted data.

**Decoding only reads contents. Signature verification and token validation against the proper profile establish the trust required to use claims.**

## 2. Distinguishing JWT Library Operations

Function names are inconsistent across libraries. Never infer protection guarantees solely from names like `decode`, `parse`, `verify`, or `validate`; read the documentation and contract of the exact library version in use.

| Operation | Typical Action | What Cannot Be Concluded |
| --- | --- | --- |
| Decode | Base64URL-decodes and reads JSON header/payload | Does not prove signature, issuer, or permissions |
| Parse | Analyzes structure and format; depending on library may include verify | Does not inherently mean the token is authenticated |
| Verify signature | Checks signature against supplied algorithm and key | Does not guarantee valid issuer/audience/timestamps/profile |
| Validate token/profile | Checks signature or protection mechanism plus policy/profile constraints | Meaningful only if policy includes all necessary checks |
| Decrypt JWE | Decrypts encrypted content | Does not prove all claims are valid or the sender is a trusted issuer |

Some libraries expose a `decode` API with an option like `verifySignature=true`; others separate `decode` and `verify`. Some `parse` functions return a verified object when given keys and algorithms; others only parse structure. An API named `validate` might still check only certain claims or rely on inappropriate defaults.

Check precisely:

- Does the function verify the signature or merely decode?
- Where does the function obtain keys?
- Are allowed algorithms drawn from configuration, or does it accept `alg` from the token automatically?
- Does it validate `iss`, `aud`, `exp`, `nbf`, and token type?
- Does it support required claims and schema validation?
- Are verification failures thrown, returned as status, or turned into an empty result?
- Are there options that accidentally disable signature verification or claim validation?

## 3. Trust Boundary: Data Before vs. After Verification

Before the signature or protection mechanism is verified, the token is untrusted input. Header and payload can be crafted by anyone.

For example, an attacker can craft a JWT string with the payload:

~~~json
{
  "sub": "admin",
  "role": "administrator",
  "iss": "https://identity.example.org",
  "aud": "https://api.example.org",
  "exp": 1999999999
}
~~~

If the application only decodes and reads `role`, the attacker can alter the payload to `administrator` without any signing key. Having the right number of segments and valid JSON does not make claims trustworthy.

An easy-to-apply implementation rule:

- Data decoded prior to verification may be used only for controlled diagnostics or as a lookup hint within a trusted allowlist.
- Never use unverified claims to construct principals, grant roles, choose tenants, read data, or cause side effects.
- Transfer results into a trusted context only after all mandatory steps succeed.
- If verification or validation fails, never continue processing using decoded claims.

Even after a valid signature, claims must still be interpreted according to issuer, audience, and profile. A signature proves the data was signed with the corresponding key; it does not prove the issuer granted a claim under business policy or that the claim suits the current endpoint.

## 4. Why a Valid Signature Is Still Not Enough

Do not replace a decode-only bug with the assumption that `verify signature` alone suffices. Signature verification is just one step in accepting a token.

| Check | Question to Answer |
| --- | --- |
| Structure | Is the token properly formatted and within size limits? |
| Algorithm | Is `alg` in the profile's allowlist? |
| Key | Does the key come from a trusted source and the right issuer? |
| Signature | Is the signature valid over the exact signing input? |
| Issuer | Does `iss` match the configured issuer? |
| Audience | Does `aud` include the current resource server identifier? |
| Time | Are `exp`, `nbf`, and `iat` valid per policy? |
| Token type | Is this the token type accepted by the endpoint? |
| Claims/profile | Are required claims, data types, and semantics valid? |
| Authorization | Does the principal have permission to perform the action on the specific resource? |

For example, an access token properly signed by a trusted issuer but carrying an audience for the profile API must not be accepted at the payments API. A valid signature does not substitute for audience checks.

## 5. Selecting Algorithms from Policy, Not from the Token

The JOSE header has an `alg` field naming the algorithm. Prior to verification, this header remains sender-supplied data.

Never let the library accept any algorithm requested by the token. The application must configure an allowlist per issuer and token profile. If the profile allows only RS256, tokens declaring HS256, `none`, or other algorithms must be rejected.

Key principles:

- Reject `alg=none` in profiles requiring signatures.
- Never confuse an RSA public key with an HMAC secret.
- Never reuse one key across multiple incompatible algorithms.
- Validate configured key type, key usage, and algorithm.
- Never automatically fall back to another algorithm when verification fails.

If the library exposes options like `algorithms`, `allowedAlgorithms`, `verificationMethod`, or similar, configure them explicitly rather than leaving permissive defaults.

## 6. Selecting Verification Keys from Trusted Sources

### 6.1. `kid` Is Only a Key Lookup Hint

The header may include `kid` to point to a key in a JWKS. Reading the header before verification may be needed to select the key, yet `kid` must never be treated as proof of the issuing source.

Safe workflow:

1. Determine the expected issuer from configuration or a trusted issuer list.
2. Read the unverified `kid` as a lookup index.
3. Search for keys solely within the key set bound to that issuer.
4. Check key type, algorithm, key use, and key status.
5. Verify the signature.
6. After verification, verify `iss` matches the selected issuer exactly.

Never fetch keys from arbitrary URLs inside the token such as `jku` or `x5u`. Never use `kid` as a file path or URL. Never try keys from every issuer and accept whichever verifies.

### 6.2. JWKS and Caching

When using JWKS, the endpoint must come from trusted metadata/configuration. Enforce caching policies, refresh when encountering new `kid` values, handle revoked keys, and rate-limit refreshes to prevent DoS.

If no suitable key is found, reject the token. Never fall back to decode-only or skip signature verification when the JWKS endpoint is temporarily unavailable.

### 6.3. Never Use Token-Supplied Keys as Trust Anchors

Some JOSE headers may include `jwk` or certificate chains per profile. This data can assist in verifying a proof or supplying a public key, yet by itself never proves the issuer is trustworthy.

For example, DPoP carries a public JWK inside the proof JWT to verify proof-of-possession. The resource server must still validate the binding between the proof and the access token per RFC 9449. Never apply token-borne public-key selection to regular access tokens and treat the signature as trusted.

## 7. Checking Issuer, Audience, and Time After Verification

### 7.1. Issuer

Match `iss` against the configured issuer exactly. Do not accept a token merely because `iss` looks like a URL or belongs to a familiar domain. If multiple issuers are supported, each must maintain separate trust configuration, algorithms, key sets, and profiles.

### 7.2. Audience

Verify `aud` against the resource server's identifier. Under RFC 7519, `aud` can be a string or an array of strings; consumers must handle both per profile and perform exact matching.

Never use substrings, loose wildcards, or prefixes to conclude an audience matches. Tokens intended for another API must be rejected even if validly signed.

### 7.3. Time

- `exp`: reject expired tokens per `NumericDate` rules and configured clock skew.
- `nbf`: reject tokens before their valid start time.
- `iat`: validate reasonableness and apply maximum token age if required by profile.

Never assume a library checks all time claims automatically. Some libraries check `exp` only when an option is enabled; some do not require `exp` unless the application adds it to required claims. Configure mandatory checks explicitly.

## 8. Verifying the Right Token Type and Profile

A JWT can be an access token, ID Token, client assertion, request object, or internal token. Never accept any validly signed JWT at every endpoint.

- APIs typically require access tokens carrying the resource server's audience.
- OIDC clients check ID Tokens per OIDC Core; an ID Token's audience is the client.
- Token endpoints verify client assertions per a separate profile.
- DPoP verifiers validate proof JWTs per RFC 9449.

If the profile specifies `typ`, enforce it per profile. For example, RFC 9068 JWT access tokens use media type `at+jwt`. `typ` does not replace signature, issuer, audience, timestamps, or required claims.

Separating profiles prevents cross-JWT confusion: a token valid for one purpose being misused for another.

## 9. JWE: Decrypting Does Not Mean the Token Is Accepted

With JWE, a library may decrypt content successfully. That indicates the recipient holds the matching key and the content passed the algorithm's encryption/integrity checks. However, not every JWE model authenticates the sender's identity.

For instance, under public-key encryption to a recipient, anyone possessing the recipient's public encryption key can construct a JWE addressed to that recipient. Successful decryption does not prove the content was issued by the expected issuer.

When source authentication is required, the profile may mandate a JWS nested inside the JWE or a separate sender-authentication mechanism. After decryption, you must still verify the signature (if required by profile), issuer, audience, timestamps, token type, and authorization.

Do not confuse:

- Decode: reading encoded data.
- Decrypt: decrypting JWE-protected content.
- Verify: verifying signature/MAC with a key.
- Validate: enforcing all acceptance conditions per profile and policy.

## 10. Configuring the Library to Fail Closed

A safe implementation should provide one clear entry point per token profile. Pseudocode example:

~~~text
function authenticateAccessToken(compactToken):
    enforceTokenSizeLimit(compactToken)

    header = parseUntrustedProtectedHeader(compactToken)
    untrustedClaims = parseUntrustedClaims(compactToken)
    issuerConfig = trustedIssuerRegistry.find(untrustedClaims.iss)
    if issuerConfig is missing:
        reject("untrusted issuer")

    require header.alg in issuerConfig.allowedAlgorithms
    key = issuerConfig.keySet.find(header.kid)
    require key exists
    require key.type and key.use match configured profile

    verified = jwtLibrary.verifySignature(
        compactToken,
        key,
        algorithms = issuerConfig.allowedAlgorithms
    )
    require verified

    claims = jwtLibrary.readVerifiedClaims(compactToken)
    require claims.iss == issuerConfig.issuer
    require audienceMatches(claims.aud, thisResourceServer)
    require timeClaimsAreValid(claims)
    require tokenTypeMatches(claims, header, "access-token-profile")
    require claimsConformToProfile(claims)

    return TrustedPrincipal.fromVerifiedClaims(claims)
~~~

This pseudocode illustrates boundaries; function names do not represent any specific library API. An unverified issuer may serve solely as a lookup hint into a fixed trusted registry; never use it to establish new trust or fetch metadata/JWKS from token-supplied URLs. If an endpoint accepts only one issuer, or the issuer is determined by tenant/route, derive the expected issuer from endpoint configuration and still match the `iss` claim exactly after verification.

The function returning `TrustedPrincipal` must execute only after every mandatory condition passes. Never return an unverified claims object expecting callers to remember to check it themselves.

### 10.1. Separating Decode APIs from Authenticate APIs

If the application needs decoding for display/debugging, name functions and return types to make untrusted status unmistakable, for example:

~~~text
UntrustedTokenPreview decodeForDiagnostics(rawToken)
TrustedPrincipal authenticateAccessToken(rawToken)
~~~

Never share the same `User`, `Principal`, or `Claims` type for both unverified and verified data. Distinct types help code reviewers spot whether data paths can flow into authorization.

Never allow business code to call `decode` directly and construct principals itself. Centralize verification behind a clearly configured, independently tested boundary.

## 11. Common API/Library Integration Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `decode` and trusting claims | Forged tokens can create fake principals/roles | Use results only after verify and validate |
| Assuming `parse` always verifies signatures | Might be using a structure-only parser | Read library contract and check tests |
| Calling `verify` without checking audience | Tokens for another API get accepted | Validate `aud` per resource server |
| Using keys fetched from header URLs | Attacker can control the key source | Use trusted configured issuer/JWKS |
| Letting the library accept any `alg` | Algorithm confusion or unwanted algorithms accepted | Algorithm allowlist |
| Disabling expiration validation to fix failing tests | Expired tokens accepted in production | Use proper clocks/test fixtures, keep validation enabled |
| Catching all exceptions and continuing with decoded claims | Verification failures turn into success | Fail closed, return explicit auth errors |
| Sharing one validator across all token types | ID Token/assertion used as an access token | Dedicated validators per profile |
| Treating JWE decryption as issuer authentication | Content crafted by another party accepted | Validate sender/profile additionally |
| Sharing one validator with undifferentiated issuers/keys | Tokens from another issuer misattributed trust | Bind issuer, key set, and profile |

## 12. Handling Verification Failures Safely

Invalid tokens must lead to authentication rejection. Never continue using decoded claims, fall back to an arbitrary key, or switch to a weaker algorithm.

Internal failures should be differentiated for observability:

- Malformed token or exceeded size limit.
- Disallowed algorithm.
- Key not found or incompatible key.
- Invalid signature.
- Wrong issuer/audience/token type.
- Expired or not-yet-valid token.
- Claims failing schema/profile checks.
- Dependency such as JWKS endpoint unavailable.

On the client/API side, responses should follow the active protocol without leaking internal details like public key selection, issuer configuration, or stack traces. Logs can record error codes and correlation IDs, but never raw JWTs, secrets, or sensitive full claims.

When the JWKS endpoint or validation dependency is unavailable, never turn that error into successful verification. Rely on valid caches per defined policy or reject; never fall back to decode-only.

## 13. Validating Input Before Calling the Library

JWT libraries sit on the parser-facing attack surface. Bound inputs and choose safe parsers:

- Limit total token size and header/payload sizes.
- Limit segment count and accept only profile-supported serializations.
- Treat malformed JSON and invalid encodings as errors.
- Enforce a policy for duplicate JSON member names; prevent different parsers from interpreting the same token differently.
- Handle `crit` per JOSE; reject unsupported critical header parameters.
- Never fetch external URLs or references automatically just because a header contains them.
- Disallow out-of-profile algorithms, key types, or compression.
- Keep libraries updated for security patches.

Do not reimplement signing or JWT decryption algorithms when maintained standard libraries already provide them. Application code should focus on trust policy configuration, token profiles, and error handling.

## 14. Testing to Prove Decode Is Not Used Instead of Verify

A thorough test suite requires both valid tokens and deliberately invalid ones:

| Scenario | Can Decode/Parse Succeed? | Expected Authentication Outcome |
| --- | --- | --- |
| Token with valid signature, issuer, audience, timestamps, and profile | Yes | Accept |
| Modified payload keeping old signature | Possibly | Reject signature |
| Self-crafted token with `role=admin`, no trusted signature | Yes | Reject |
| `alg=none` in a signature-required profile | Yes | Reject |
| Algorithm outside allowlist | Yes | Reject |
| Valid signature with key not belonging to trusted issuer | Yes | Reject |
| `iss` mismatch | Yes | Reject |
| `aud` targeting another API | Yes | Reject |
| Past `exp` or future `nbf` | Yes | Reject |
| Valid signature but wrong `typ`/profile | Yes | Reject |
| ID Token sent to API | Yes | Reject |
| Non-existent `kid` | Yes | Reject after bounded refresh |
| JWKS endpoint unavailable with no valid cached key | Yes | Reject |
| Successful JWE decryption lacking profile-required sender auth | Yes | Do not accept automatically |
| Claims missing required fields or wrong types | Yes | Reject |

Beyond unit tests, include integration tests using exact production-like library configurations and key sources. Tests must cover both positive and negative paths, verifying no fallback branch turns a verify failure into an authenticated principal.

## 15. Code Review Checklist

When reviewing a JWT library integration, ask:

- Which exact function verifies the signature/MAC?
- Is there any code path that only calls `decode` and consumes claims?
- Do unverified and verified results have separate data types/APIs?
- Is the algorithm allowlist statically configured per issuer/profile?
- Are keys sourced from trusted configuration/JWKS?
- Is `kid` used strictly as a lookup hint within the right key set?
- Are issuer, audience, expiration, not-before, and token type validated?
- Are required claims and schemas validated?
- Are access tokens, ID Tokens, assertions, and proof JWTs separated?
- Do verification, key lookup, and dependency errors fail closed?
- Are tokens ever written to logs, URLs, exceptions, or tracing?
- Are there tests for modified payloads, wrong issuers, wrong audiences, expiration, and wrong algorithms?

If you cannot clearly answer what a library function does, do not use it to construct principals or grant permissions.

## 16. Self-Check Scenario

An API uses a JWT library. A developer calls `decode`, reads `sub` and `roles`, and builds a user context. In tests, the token has `roles=[admin]` and the API succeeds. After deployment, an attacker crafts a token with an identical payload but no valid signature.

**Question 1:** Why could the test still pass?

**Answer:** The test only proved the parser could read the payload and the code consumed the claims; it did not prove signatures were verified. If the test fixture skipped signature checks or hit a decode-only branch, a forged token can still create a user context.

**Question 2:** Is simply changing `decode` to `verify` enough?

**Answer:** Not necessarily. You must verify that the library's `verify` API actually checks signatures using trusted keys and an algorithm allowlist, and then validates issuer, audience, timestamps, token type, and schema.

**Question 3:** What if signature verification succeeds, yet `aud` targets another API?

**Answer:** Reject. A valid signature does not make a token intended for another API valid at the current API.

**Question 4:** Can you decode a token prior to verification to select a key by `kid`?

**Answer:** You can read the unverified header as a lookup hint within a key set already bound to a trusted issuer. Never trust `kid` as proof, fetch keys from token-specified URLs, or use unverified claims to grant permissions.

## 17. Takeaways

`decode` and `parse` may only read token structure; they do not inherently verify signatures. Verifying a signature only proves the signature matches the algorithm and key used; it is insufficient to conclude the token is intended for the API, unexpired, of the right type, and compliant with the profile.

Configure algorithm allowlists, retrieve keys from trusted sources, validate issuer/audience/time/token type/schema, and construct principals strictly from fully verified results. Never fall back to decoded claims when any protection check fails.

**Do not ask "can the library read the JWT?"; ask "did the library verify the token against the consumer's exact trust policy and profile?".**

## References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signing input and signature verification.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE decryption and content protection.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK and JWKS.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm verification, issuer/audience validation, and token profile separation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): public JWK and contextual proof JWT verification.
