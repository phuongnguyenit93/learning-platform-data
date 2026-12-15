# `alg` in the JOSE Header and the Verifier's Algorithm Allowlist

## 1. Context and Objective

A JSON Web Token (JWT) is typically protected using JSON Web Signature (JWS) or JSON Web Encryption (JWE). The JOSE Header carries parameters describing how the token is protected. Among them, `alg` (**algorithm**) indicates the algorithm used. This information is required to process the token, but because the header comes from the sender, it is **untrusted before cryptographic verification**.

For a signed JWT, the security objective is not to "use whatever algorithm the token requests," but rather:

1. The verifier predefines an **algorithm allowlist** for each token type, issuer, and usage context.
2. A token is processed only if `alg` belongs to that policy and matches a trusted verification key.
3. The verification library actually verifies the signature using the exact bound algorithm and key; Base64URL decoding must never be treated as verification.
4. After the signature is valid, the application must still validate relevant claims such as `iss`, `aud`, `exp`, `nbf`, and the accepted token type.

This lesson applies to **JOSE/JWT in general**, independent of any specific programming language, framework, or identity provider.

## 2. What Does `alg` Represent?

In **JWS**, `alg` identifies the algorithm used to create and verify a signature or Message Authentication Code (MAC). A JWS Compact JWT has the structure:

```text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
```

Example of a decoded protected header:

```json
{
  "typ": "JWT",
  "alg": "PS256",
  "kid": "issuer-key-2026-01"
}
```

- `typ` indicates the expected object type; for a JWT, it may be `JWT` or a more explicit protocol-specific type.
- `alg: "PS256"` declares that the JWS uses RSA-PSS with SHA-256.
- `kid` is a key identifier hint for looking up a key **within a key set already trusted by the verifier**; by itself, it does not prove that the key is trusted.

With JWS Compact, the header is a protected header and is part of the signed data. **Header contents have integrity only after signature verification succeeds.** Before verification, an attacker can modify `alg`, `kid`, or any byte of the token.

In **JWE**, `alg` has a different meaning: it identifies the **key management or key agreement** algorithm (for example, `RSA-OAEP-256`), whereas `enc` identifies the **content encryption** algorithm (for example, `A256GCM`). Do not use a JWS allowlist to decide whether to accept a JWE, or vice versa.

| JOSE Type | `alg` Describes | Important Additional Parameters | Examples |
| --- | --- | --- | --- |
| JWS | Signature/MAC algorithm | `kid`, `typ`, `crit` when used | `PS256`, `ES256`, `HS256` |
| JWE | Key management/agreement algorithm | `enc` for content encryption | `RSA-OAEP-256` with `A256GCM` |

## 3. Why Must `alg` Not Determine Policy on Its Own?

The header is read **before** verification to choose how to process the token, so `alg` is sender-controlled input. If a program automatically trusts this choice, it may inadvertently accept a weak algorithm or verify with the wrong key type.

Two classic scenarios:

**Bypassing signatures with `alg: "none"`.** JOSE defines `none` for JWS objects that are not protected by a signature. For an API or login system that requires JWT authentication, if the library accepts `none` based on the token header, a sender can craft an arbitrary payload without a valid signature. Therefore, the policy of a typical authentication system must reject `none`. The existence of `none` in the specification does **not** mean unsigned tokens are accepted in every application.

**Asymmetric-symmetric algorithm confusion.** Suppose a service intends only to verify `RS256` signatures using an RSA public key. If the verifier instead trusts `alg: "HS256"` supplied by the token and treats that same RSA public key as an HMAC secret, an attacker who knows the public key can compute a valid MAC for a forged token. The vulnerability arises when **the application/library mixes up the key type and algorithm**, not because `HS256` itself is inherently insecure.

Core principle:

> `alg` in a token is only a value to be **checked against a predefined policy**. It must never expand the set of allowed algorithms or select a key outside the verifier's trust boundary.

## 4. Common JWS Algorithms and Acceptance Conditions

| `alg` | Mechanism | Verification Key | Policy Notes |
| --- | --- | --- | --- |
| `HS256` | HMAC-SHA-256, symmetric | Shared secret | Use only a random secret with sufficient entropy (typically at least 256 bits); do not use guessable passwords as keys. Anyone holding the secret can mint tokens. |
| `RS256` | RSA PKCS#1 v1.5 + SHA-256 | RSA public key | Suitable if the system uses RSA and manages keys properly; requires a sufficiently strong RSA key (typically at least 2048 bits). |
| `PS256` | RSA-PSS + SHA-256 | RSA public key | Modern choice for RSA signatures when both issuer and verifier support it. |
| `ES256` | ECDSA + SHA-256 | EC P-256 public key | Must use the right curve and verify the ECDSA signature in proper JOSE format. |
| `EdDSA` | Edwards-curve DSA | Matching public key, e.g. Ed25519 | Enable only when the ecosystem and library support the exact configured variant/key. |
| `none` | JWS without signature protection | None | **Disallowed** for tokens used to authenticate identity or grant access. |

Suffixes like `256`, `384`, and `512` in algorithm names are not enough to infer all security properties; one must consider the mechanism, key size/type, key generation, and actual support. An application **does not need to enable every strong algorithm**. For example, if the issuer only signs with `PS256`, the corresponding verifier allowlist can contain only `PS256`.

Critical constraints to enforce:

- **Never mix key roles:** an RSA/EC public key must never be used as an HMAC secret key. A single key should be used with only **one algorithm** as bound by configuration.
- **Do not choose algorithms based on library availability:** just because a library supports ten algorithms does not mean the application allows all ten.
- **Do not accept unexpected algorithms for "compatibility":** changing or adding an algorithm must be accompanied by trusted configuration updates, key distribution, and testing.
- **Do not treat `kid` or JWK parameters as an authorization source:** they assist in key selection but do not establish trust policy.

## 5. Designing a Verifier-Side Allowlist

The allowlist must originate from server-side configuration or governed policy, **not** from a list self-declared by the token. It should be segmented by **issuer**, **token type**, **audience**, or the corresponding trust boundary.

Conceptual configuration example for an API that only accepts JWS access tokens:

```yaml
tokenVerification:
  tokenType: access-token
  representation: JWS
  trustedIssuer: https://identity.example
  expectedAudience: orders-api
  allowedAlgorithms:
    - PS256
  keySource: preconfigured-issuer-jwks
  acceptedKeyType: RSA
```

This is an **illustrative configuration**, not a mandatory schema for any specific library. `preconfigured-issuer-jwks` denotes a public key source configured and controlled by the operator. It does not mean allowing the token to supply a JWKS URL on its own.

If a system supports multiple issuers or multiple token types, each context needs an explicit policy. For instance, an internally issued JWT using `HS256` should not automatically be accepted at an endpoint that only accepts partner tokens signed with `PS256`.

### Key and Algorithm Binding

When selecting a key, verify all of the following together:

1. The key originates from the **trusted source designated for that issuer/context**.
2. `kid`, if used, matches a key in the configured set; an unknown `kid` must be rejected per policy without triggering arbitrary lookups.
3. The token's `alg` is in the allowlist and matches the algorithm bound to the selected key.
4. The key properties (`kty`, curve `crv`, key length, and JWK attributes `use`, `key_ops`, `alg` when present) fit the verification operation and do not conflict with policy.

Headers may contain `jku`, `jwk`, `x5u`, or `x5c`. Never automatically trust an embedded key or fetch an arbitrary URL supplied by the token: doing so can lead to **trusted key substitution**, **SSRF**, or bypassing issuer boundaries. If JWKS must be fetched over the network, the URL and refresh rules must be controlled on the verifier side, with TLS, connection limits, caching, and proper key rotation procedures.

## 6. Secure JWS Verification Flow

Processing diagram:

```mermaid
flowchart TD
    A["Receive JWT from untrusted source"] --> B["Select policy from trusted API/issuer context"]
    B --> C["Check format, size, parse protected header"]
    C --> D{"alg in allowlist?"}
    D -- No --> X["Reject"]
    D -- Yes --> E["Select key from trusted source"]
    E --> F{"alg and key type match policy?"}
    F -- No --> X
    F -- Yes --> G["Verify signature/MAC with locked algorithm"]
    G --> H{"Signature valid?"}
    H -- No --> X
    H -- Yes --> I["Verify iss, aud, time, typ, and business rules"]
    I --> J{"Claims valid?"}
    J -- No --> X
    J -- Yes --> K["Accept token"]
```

Platform-independent pseudocode:

```text
function verifyAccessToken(token, requestContext):
    policy = trustedPolicyFor(requestContext)
    require policy.expectedFormat == "JWS"

    header = parseProtectedHeaderWithLimits(token)
    require header.hasUniqueString("alg")
    require header.alg in policy.allowedAlgorithms
    require header.alg != "none"
    require supportedCriticalHeadersOnly(header)

    key = selectTrustedKey(policy.keySet, header.kid)
    require key exists
    require key.boundAlgorithm == header.alg
    require key.typeAndPropertiesMatch(header.alg)

    claims = verifyJwsSignature(
        token,
        key,
        allowedAlgorithms = [key.boundAlgorithm]
    )
    require signatureVerificationSucceeded

    require claims.iss == policy.expectedIssuer
    require policy.expectedAudience in claims.aud
    require claims.exp is valid and not expired
    require claims.nbf is absent or already effective
    require tokenTypeAndApplicationRulesMatch(claims, header, policy)
    return claims
```

The pseudocode describes the verification conditions; exact function names and error handling depend on the library. Policy selection must rely on configured trust boundaries. In a multi-issuer system, an unverified `iss` value may be used **only as a routing hint into the pre-allowed issuer set**, after which `iss` must still be re-verified once the signature is valid; never use an arbitrary `iss` to trust a new key or URL.

Additional notes:

- For JWS JSON Serialization, require `alg` to reside in the **protected header** and reject duplicate/conflicting fields between the protected and unprotected sections. If only JWT Compact is supported, reject other serializations upfront.
- Avoid accepting JSON with duplicate header names (for example, two `alg` fields) that cause different interpretations across parsers.
- Do not ignore unsupported `crit` extension parameters. Do not enable detached payload mode or `b64=false` unless required by the protocol and properly implemented.
- Limit token length, header size, number of keys tried, and processing time to prevent resource exhaustion.
- Check `typ`/JWT type and appropriate claims to avoid confusing ID tokens, access tokens, or other JWT types within the same application.
- Simply **decoding** the payload to JSON, checking syntax, or seeing that `exp` has not expired **is not** signature verification.

## 7. Algorithm Confusion Attack Illustration

Suppose an API expects:

```text
Expected: JWS alg = RS256
Trusted verification key: RSA public key of issuer
```

An attacker obtains the issuer's public key (which may legitimately be public) and sends a token with the protected header:

```json
{
  "alg": "HS256",
  "typ": "JWT"
}
```

The attacker computes an HMAC using the raw public key data as the "secret." A **buggy** verifier is vulnerable if it trusts `HS256` from the header and passes the public key into the HMAC verification function. A **correct** verifier has an allowlist of `["RS256"]` and rejects immediately upon reading `alg: "HS256"`; even if the policy contains multiple algorithms, **algorithm–key binding** must still block using an RSA public key as an HMAC key.

This example illustrates why merely checking "the token has a signature" or "the library returned a payload" is insufficient. The security condition is **right algorithm, right key, right issuer, and right usage context**.

## 8. When Handling JWE: Separate `alg` and `enc` Allowlists

If an application receives encrypted JWTs, JWE typically involves two layers of selection:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "recipient-key-01"
}
```

- `alg` specifies the key management or key establishment method used to protect the content encryption key.
- `enc` specifies the authenticated content encryption cipher.
- The recipient must allow **both** `alg` and `enc` per policy and verify that authenticated decryption succeeds.
- **Encryption alone does not prove who issued the token.** If proof of issuer is required, the protocol must bind identity or use nested signing and encryption under explicit rules.

Do not let an endpoint expecting JWS unexpectedly accept JWE, or dynamically switch verification mechanisms based on untrusted headers. If nested JWTs are used, explicitly specify the verification order, token type, and policy for each layer.

## 9. Common Implementation Mistakes

| Mistake | Potential Consequence | Remediation |
| --- | --- | --- |
| Allowing every `alg` the library supports | Tokens using unintended algorithms are still attempted for verification | Explicitly specify an allowlist when calling the verification API |
| Accepting `none` for access tokens | Unsigned tokens may be accepted | Reject `none` in the authentication policy |
| Mixing `HS256` and `RS256` on the same key material | Algorithm confusion | Bind algorithm, key type, and purpose per key |
| Using a weak password as an HMAC key | Attackers holding a token can brute-force the key offline | Use a strong random secret and rotate keys per procedure |
| Using `jku` or `jwk` from the header as a trust source | Key substitution, potentially leading to SSRF | Use only preconfigured key sources |
| Checking signature only without validating `iss`, `aud`, `exp` | Signed tokens intended for a different recipient, source, or past expiry are misused | Validate all relevant claims and token purpose |
| Calling decode instead of verify | Forged payloads are treated as trusted | Grant access only after cryptographic verification succeeds |
| Automatically expanding the allowlist when adding a new key | Unintentionally alters security guarantees | Manage algorithm changes separately from key rotation |

## 10. Testing Algorithm Acceptance Policy

Suppose the verifier only allows `PS256` with an appropriate RSA key from a trusted issuer:

| Test Case | Expected Result |
| --- | --- |
| JWS `PS256`, valid signature, matching issuer/audience/validity window | **Accept** |
| JWS `PS256` with invalid signature | **Reject** |
| JWS `RS256` or `HS256`, even with a valid `kid` | **Reject** (outside allowlist) |
| JWS `alg: "none"` and empty signature | **Reject** |
| Header missing `alg`, non-string `alg`, or duplicate `alg` fields | **Reject** |
| `PS256` but `kid` is absent from the trusted key set | **Reject** |
| `PS256` but the selected key is EC or an HMAC key | **Reject** |
| Header points to an unknown `jku` URL hosting a sender-controlled key | **Do not fetch/trust URL; reject** |
| Valid signature but wrong `aud`, wrong `iss`, expired, or wrong token type | **Reject** |
| Header includes `crit` requiring an unsupported extension | **Reject** |
| JWE submitted to an endpoint expecting JWS only | **Reject** |

In operations, log **rejection reason categories** (disallowed algorithm, invalid key, invalid signature, invalid claims) for monitoring and investigation, without exposing secrets, key details, or sensitive token contents in public responses.

## 11. Key Takeaways

- `alg` is the token's claim about its algorithm; **the verifier** decides which algorithms are accepted.
- Allowlists must be configured per JWT type, issuer, and context—never dynamically taken from the JOSE Header.
- Accepting an algorithm is safe only when **algorithm, key type, trusted key, and verification operation** match.
- For JWS, verify the signature before trusting claims. For JWE, check both `alg` and `enc` separately.
- Explicit rejection test cases are needed for `none`, algorithm confusion, dynamic key sources, and decode/verify misuse.

### Standards References

- **RFC 7515 — JSON Web Signature (JWS):** JWS structure, protected/unprotected headers, and signature verification.
- **RFC 7516 — JSON Web Encryption (JWE):** JWE structure, `alg`, and `enc`.
- **RFC 7518 — JSON Web Algorithms (JWA):** JOSE algorithm identifiers and parameters.
- **RFC 7519 — JSON Web Token (JWT):** JWT representation and claims.
- **RFC 8725 — JSON Web Token Best Current Practices:** secure practices, preventing algorithm confusion, key binding, and JWT typing.
