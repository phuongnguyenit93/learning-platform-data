# EdDSA and Verifying Support Across Profiles, Libraries, and Systems

## 1. EdDSA in the JWT Ecosystem

In **Security - JSON Web Token (JWT)**, the issuer typically signs tokens so recipients can verify integrity and issuing source. When a JWT is represented per the **JSON Web Signature (JWS)** standard, the **EdDSA** algorithm enables elliptic-curve digital signatures using a private/public key pair.

EdDSA is the name of the signature algorithm family standardized in RFC 8032. In JOSE/JWA, RFC 8037 defines the `alg` value as **`EdDSA`**, utilizing two curve variants:

- **Ed25519:** uses the Edwards 25519 curve.
- **Ed448:** uses the Edwards 448 curve.

The issuer keeps the **private key** to sign. APIs or services receive the **public key** from a trusted source to verify. A party with only the public key can check signatures but cannot produce valid signatures for new messages under standard security assumptions.

EdDSA provides integrity and key-based source authenticity. It **does not encrypt the JWT payload**. A standard JWS Compact header and payload are only encoded for representation using Base64URL; anyone holding the token can decode and read the claims. If data needs to remain secret, minimize information placed in the token or use an encryption mechanism such as JWE.

This lesson belongs to the **Signature Algorithms** chapter of the **Security - JSON Web Token (JWT)** module. Focus is on EdDSA in JOSE, the differences between Ed25519 and Ed448, and how to verify end-to-end support from protocol profiles down to libraries and deployed systems. Content applies independently of programming language and framework.

## 2. EdDSA, Ed25519, and Ed448

### 2.1. Key Pairs and Signatures

EdDSA uses an asymmetric key pair:

- **Private key:** initial secret data (seed) used to create signatures.
- **Public key:** point on the curve corresponding to the private key, distributed to verifiers.
- **Signature:** fixed byte sequence per the curve variant.

Unlike ECDSA, EdDSA does not require the application to select a fresh random nonce for every signing call. Standard EdDSA uses deterministic signature generation derived from the private key and message. This eliminates an entire class of implementation bugs caused by ECDSA nonce reuse, yet it does not make the private key any less sensitive: if the seed is leaked, an attacker can still forge tokens.

Keys must be generated using a cryptographic library and a secure randomness source. Deterministic signing **does not mean** key generation can use predictable input.

### 2.2. Sizes and Characteristics of the Two Variants

| Property | Ed25519 | Ed448 |
| --- | ---: | ---: |
| Curve | Edwards25519 | Edwards448 |
| Public key length | 32 bytes | 57 bytes |
| Private key seed length | 32 bytes | 57 bytes |
| Signature length | 64 bytes | 114 bytes |
| Standard variant's internal hash | SHA-512 | SHAKE256 with 114-byte output |
| JWA `alg` value | `EdDSA` | `EdDSA` |
| JWK `crv` value | `Ed25519` | `Ed448` |

**Note:** the JWS algorithm name is `EdDSA` for both curves; the key's `crv` field indicates whether Ed25519 or Ed448 is used. Do not confuse the curve name with the `alg` value.

Ed25519 is broadly supported across modern cryptographic ecosystems. Ed448 is also standardized, though practical support is often less widespread. Never assume a library supports Ed448 just because it supports Ed25519, or vice versa.

### 2.3. Standard EdDSA vs. Prehash Variants

RFC 8032 describes Ed25519, Ed448, and prehash variants such as Ed25519ph and Ed448ph. **The `EdDSA` value in JWA per RFC 8037 uses the standard Ed25519/Ed448 algorithms (PureEdDSA) and does not automatically equate to `ph` variants.**

Consequently, if a library exposes similarly named options like `Ed25519ph`, `Ed448ph`, `Ed25519ctx`, or a prehash API, you cannot assume that option is compatible with JWS `alg: EdDSA`. Both sides must implement the exact profile specified by the protocol.

### 2.4. Deterministic Signatures Are Not an Anti-Replay Mechanism

Given the same private key and signing input, standard EdDSA produces a deterministic signature. This is helpful for implementation and testing because signing output is reproducible. However:

- Deterministic signatures do not make tokens expire.
- Deterministic signatures do not stop a bearer token from being replayed.
- Signature strings should not be used as unique session identifiers.
- For session management or anti-replay, use expiration, audience, revocation state, `jti`, or appropriate token-binding mechanisms.

## 3. How EdDSA Is Represented in JOSE/JWT

### 3.1. `alg` and `crv` Have Distinct Roles

In JWS, the protected header may contain:

```json
{
  "alg": "EdDSA",
  "typ": "JWT",
  "kid": "issuer-ed25519-2026-11"
}
```

In JWK, the public key for Ed25519 can be represented as:

```json
{
  "kty": "OKP",
  "crv": "Ed25519",
  "kid": "issuer-ed25519-2026-11",
  "use": "sig",
  "alg": "EdDSA",
  "key_ops": ["verify"],
  "x": "<base64url-public-key>"
}
```

The key values above are placeholder examples, not real keys. Field meanings:

| Field | Meaning |
| --- | --- |
| `alg` in JWS/JWK | JWA algorithm: `EdDSA` |
| `kty` | Key type: `OKP` (Octet Key Pair) |
| `crv` | Curve: `Ed25519` or `Ed448` |
| `x` | Public key in Base64URL |
| `d` | Private key seed; must never be published in public JWKS |
| `kid` | Key identifier for lookup in a trusted key set |
| `use` | Intended usage, typically `sig` |
| `key_ops` | Permitted operations, e.g. `verify` |

**Never use `kty: EC` for EdDSA keys** simply because EdDSA is also elliptic-curve based. In JWK, Ed25519 and Ed448 belong to key type `OKP` with the corresponding `crv`.

### 3.2. JWK for Ed448

An Ed448 JWK uses the same structure, except `crv` is `Ed448` and the public key `x` is 57 bytes before Base64URL. Example:

```json
{
  "kty": "OKP",
  "crv": "Ed448",
  "kid": "issuer-ed448-2026-11",
  "use": "sig",
  "alg": "EdDSA",
  "key_ops": ["verify"],
  "x": "<base64url-ed448-public-key>"
}
```

Never place `d` into a public JWKS. When exchanging private JWKs internally, protect the entire document as a secret capable of signing tokens.

### 3.3. Do Not Confuse EdDSA Format with ECDSA

JWS represents an Ed25519 signature as 64 bytes and an Ed448 signature as 114 bytes. This is the byte sequence formatted per EdDSA; it is neither an ASN.1 DER ECDSA signature nor an application-split R/S pair from ECDSA.

| Algorithm | Binary Signature Length | Unpadded Base64URL Length |
| --- | ---: | ---: |
| EdDSA with Ed25519 | 64 bytes | 86 characters |
| EdDSA with Ed448 | 114 bytes | 152 characters |

If a cryptographic API returns a custom wrapper format, verify it matches the octet representation required by JWS. Never apply ECDSA's DER conversion step to an EdDSA signature.

## 4. How EdDSA Signs a JWT

### 4.1. JWS Compact Serialization

A signed JWT in JWS Compact format consists of three parts:

```text
BASE64URL(UTF8(protectedHeaderJSON))
.
BASE64URL(UTF8(payloadJSON))
.
BASE64URL(signatureBytes)
```

Example payload:

```json
{
  "iss": "https://identity.example",
  "sub": "user-123",
  "aud": "catalog-api",
  "iat": 1893452400,
  "exp": 1893456000
}
```

Values are illustrative. `iat` and `exp` are **NumericDate**, measured in seconds since the Unix epoch. Base64URL encodes representation only and does not conceal claims.

### 4.2. Signing Input

JWS signs the exact first two encoded segments joined by a dot:

```text
header64 = BASE64URL(UTF8(protectedHeaderJSON))
payload64 = BASE64URL(UTF8(payloadJSON))

signingInput = ASCII(header64 + "." + payload64)
```

Token creation flow:

```text
signatureBytes = EdDSA_SIGN(
    privateKey,
    signingInput
)

jwt = header64 + "." + payload64 + "." + BASE64URL(signatureBytes)
```

The private key must belong to the curve matching the JWK `crv`. When signing with Ed25519, the signature is 64 bytes; with Ed448, it is 114 bytes.

```mermaid
flowchart TD
    H[Protected header JSON] --> HE[UTF-8 and Base64URL]
    P[Payload JSON] --> PE[UTF-8 and Base64URL]
    HE --> I[header64.payload64]
    PE --> I
    I --> S[EdDSA sign]
    K[Ed25519 or Ed448 private key] --> S
    S --> B[Signature octets]
    B --> E[Base64URL]
    I --> T[Three-segment JWT]
    E --> T
```

JSON field order, whitespace, or escaping can change the signed bytes. Therefore, the verifier must use the **verbatim** `header64.payload64` received from the token rather than parsing JSON and re-serializing it.

### 4.3. EdDSA Internals

JWS `EdDSA` passes the signing input directly to the corresponding Ed25519 or Ed448 algorithm. Ed25519 uses SHA-512 internally by design; Ed448 uses SHAKE256. These are internal components of EdDSA, meaning the issuer must not pre-hash the signing input into a digest before calling a generic EdDSA API.

For JOSE, use the standard PureEdDSA mode supported by the JWS library. Never substitute a prehash mode or a variant with a different context.

## 5. Verifying Support at the Protocol Profile Level

A system might support Ed25519 at the cryptographic layer while the protocol profile, identity product, or integration API still disallows it. Therefore, check from the **profile/protocol** downward before configuring an issuer.

### 5.1. Check Applicable Standards and Profiles

First identify the protocol specification or JWT/JWS profile in use:

1. Does the profile allow the JWA algorithm `EdDSA`?
2. Does the profile restrict the specific curve, e.g., Ed25519 only or also Ed448?
3. Does the profile specify key sources, JWK/JWKS publication, and how keys bind to the issuer?
4. Does the profile mandate a different algorithm due to organizational, industry, or partner policy?
5. Are there compliance or cryptographic certification requirements restricting permitted algorithms?

**Never deduce that because an algorithm is defined by an RFC, every profile must support it.** RFC 8037 brings EdDSA into JOSE; higher-level profiles may narrow the set of allowed algorithms.

### 5.2. Check Identity Provider Metadata

When integrating OpenID Connect, inspect the OpenID Provider's discovery metadata and verify the exact property for the JWT type in use. For example:

- `id_token_signing_alg_values_supported`: published signing algorithms supported for ID Tokens.
- `userinfo_signing_alg_values_supported`: signing algorithms for UserInfo Responses if the product provides that feature.
- Corresponding metadata for request objects or other message types if required by the profile, such as `request_object_signing_alg_values_supported`.
- Also inspect client registration settings and RP/OP policy if the algorithm is negotiated or pinned during registration.

These lists can differ by object type. Seeing `EdDSA` in one metadata field does not prove every token type or endpoint of that provider supports EdDSA.

If metadata does not advertise `EdDSA`, consult official documentation or confirm with the provider prior to deployment. Never unilaterally add `EdDSA` to config and assume the peer will understand it.

### 5.3. Check Integration Contracts

For systems operated by multiple teams or organizations, explicitly record in the technical contract:

- Accepted JWS `alg`: `EdDSA`.
- Supported curves: `Ed25519`, `Ed448`, or a specific subset.
- Key format: JWK `OKP`, `crv`, `x`, and how JWKS is distributed.
- Signature format: standard JWS octet signature.
- Key selection mechanism: `kid`, issuer, and key set source.
- Rotation cadence, caching, and public key refresh timing.
- Behavior when encountering unsupported algorithms, curves, or keys.

If a partner only supports Ed25519, do not send tokens signed with Ed448 even though both carry `alg: EdDSA`. The verifier must understand both the public key's curve and the actual algorithm.

## 6. Verifying Library and Cryptographic Platform Support

### 6.1. Separating the JOSE Layer from the Cryptographic Layer

Support must be verified across at least two layers:

| Layer | Required Support | Failure Example if Missing |
| --- | --- | --- |
| JOSE/JWT library | JWS `alg: EdDSA`, parse/sign/verify tokens, handle protected headers | Crypto provider has Ed25519, but JWT library has not registered EdDSA |
| Crypto provider | Generate/import/export Ed25519/Ed448 keys, sign and verify | JWT library knows the algorithm, but provider lacks the primitive or curve |
| JWK/JWKS layer | `kty: OKP`, `crv`, `x`, private `d`, import/export key | Can sign with key object, but cannot parse public JWK |
| Key storage/KMS/HSM | Store private keys and perform EdDSA signing operations | Local library works, but KMS-backed keys cannot sign |
| Runtime/OS | Runtime version, provider, and OS provide required support | Works on dev laptop, fails in production |

A library advertising EdDSA support might only support Ed25519, only support verification without signing, or only work when a specific provider is installed. Test the exact operation and curve variant.

### 6.2. Feature Verification Matrix

Track Ed25519 and Ed448 separately:

| Capability | Ed25519 | Ed448 | Evidence to Collect |
| --- | --- | --- | --- |
| Key-pair generation | Yes/No | Yes/No | Key generation test and size verification |
| Import private key | Yes/No | Yes/No | Import seed/key format actually used |
| Import public key | Yes/No | Yes/No | Import public JWK or actual key format |
| Export public JWK | Yes/No | Yes/No | `kty=OKP`, right `crv`, `x` |
| Sign JWS | Yes/No | Yes/No | Produce token with `alg=EdDSA` |
| Verify JWS | Yes/No | Yes/No | Verify token produced by an independent implementation |
| JWKS rotation | Yes/No | Yes/No | Refresh, select `kid`, retire old key |
| KMS/HSM operation | Yes/No | Yes/No | Sign/verify using real key handle |
| Production runtime | Yes/No | Yes/No | Test inside production image, OS, and configuration |

Do not mark "Yes" based solely on marketing docs or a unit test calling a primitive in a dev environment. Strong evidence is an end-to-end test using the exact library versions, providers, key formats, and target deployment environment.

### 6.3. Version and Configuration Verification

When evaluating a library, record:

- Exact name and version of the JOSE/JWT library.
- Exact name and version of the crypto provider or underlying cryptographic library.
- Runtime, OS/container image, and provider configuration.
- Signing and verification support separately.
- Ed25519 and Ed448 support separately.
- Import/export support for `OKP` JWKs and JWKS.
- Behavior for unsupported `alg`, curve mismatches, and invalid keys.
- FIPS or certification policy if the system has compliance mandates.

If an evaluated/certified cryptographic module is required, verify the exact certificate, version, operating mode, and list of approved algorithms. A library having an EdDSA feature does not prove that operation falls within the environment's certified boundary.

## 7. End-to-End Interoperability Testing Across Systems

### 7.1. Mapping the Token Path

List every component that may issue, forward, inspect, or transform JWTs:

```text
Issuer / Identity Provider
        |
        | JWS alg=EdDSA
        v
API Gateway / Reverse Proxy
        |
        v
Service A -----> Service B
        |
        v
JWKS / Key Distribution
```

Every verifier must support the same algorithm profile and key format. A gateway may reject a token before the request ever reaches a service; a service may support EdDSA while the perimeter gateway or token-inspection component does not.

### 7.2. Signer-Verifier Matrix

Test across issuer-verifier pairs rather than testing only within a single library:

| Signer | Verifier | Expected Result |
| --- | --- | --- |
| Library A, Ed25519 | Library A, Ed25519 | PASS |
| Library A, Ed25519 | Library B, Ed25519 | PASS if B declares profile support |
| Library B, Ed25519 | Gateway, Ed25519 | PASS if gateway supports and trusts issuer |
| Library A, Ed448 | Verifier with Ed25519 only | Controlled FAIL, no fallback |
| Library A, Ed25519 | Verifier with different key | FAIL |
| Library A, Ed25519 | Verifier receiving tampered token | FAIL |

Across multiple languages or platforms, generate tokens with each signer and verify them at every critical verifier. This catches differences in key import, JWK interpretation, algorithm config, and provider versions.

### 7.3. Positive and Negative Test Suites

**Positive tests:**

1. Use standard RFC 8032 test vectors to validate Ed25519/Ed448 primitives.
2. Sign a JWS with Ed25519 and verify it in at least one independent implementation.
3. Repeat with Ed448 if the system claims support.
4. Import/export the public JWK and verify signatures after distribution through JWKS.
5. Test rotation: distribute the new public key before the issuer switches to signing with the new private key.
6. Verify exact signature size after Base64URL decoding: 64 bytes or 114 bytes.

**Negative tests:**

1. Modify one byte in the header or payload: signature verification must fail.
2. Use a mismatched public key: must fail.
3. Change `alg` or use a curve different from the key: must be rejected.
4. Send a truncated, extra-byte, or malformed Base64URL signature: must be rejected.
5. Use an untrusted key, nonexistent `kid`, or wrong issuer: must be rejected.
6. Send Ed448 to a verifier supporting only Ed25519: must fail with a clear support error and never silently fall back.
7. Use a prehash variant instead of standard EdDSA: must not be accepted as JWS EdDSA.
8. Send an expired, wrong-audience, or wrong-type token: must be rejected even if the cryptographic signature is valid.

### 7.4. Load and Operational Testing

Beyond correctness, measure in a production-like environment:

- Signing and verification latency.
- Throughput under concurrent requests.
- CPU, memory, and overhead of remote KMS/HSM calls.
- JWT sizes with realistic payloads.
- JWKS refresh latency and behavior when the key endpoint is temporarily unreachable.
- Rollout time during rotation until all verifiers pick up the new public key.

Do not pick Ed25519 or Ed448 based solely on a microbenchmark. Measure using the actual library versions, runtime, key storage, load, and deployment hardware.

## 8. Safe EdDSA Rollout Workflow

### 8.1. Before Enabling in Production

1. Identify the JWT/JWS profile and confirm `EdDSA` is permitted.
2. Confirm the required curve: Ed25519, Ed448, or both.
3. Confirm issuer, verifiers, gateways, and all intermediate services support the same profile.
4. Verify the JOSE library, crypto provider, key store/KMS/HSM, and JWK formats.
5. Run test vectors and the signer-verifier matrix.
6. Configure an `EdDSA` allowlist at verifiers; bind public keys to issuer and curve.
7. Prepare rotation, rollback, and handling when a verifier fails to receive fresh JWKS.

### 8.2. Migrating from Legacy Algorithms

If a system currently uses RS256 or ES256 and wants to migrate to EdDSA:

1. Distribute the new EdDSA public key to all verifiers.
2. Configure verifiers to accept the exact approved transition algorithm set, e.g., the legacy algorithm plus `EdDSA`; bind each algorithm to its exact key type.
3. Test tokens signed with the new key across every path.
4. Switch the issuer to signing new tokens with EdDSA and monitor verification errors.
5. Wait for tokens signed with the old key to expire per TTL and allowed clock skew.
6. Remove the legacy algorithm/key from the allowlist and JWKS once no longer needed.

Never widen the allowlist to "accept any algorithm." Never allow an RSA, EC, or OKP key to be used arbitrarily with an algorithm outside its intended type. If a verifier does not yet support EdDSA, explicitly identify the component needing an upgrade or maintain a governed compatibility flow.

### 8.3. Handling an Unsupported Component

When discovering a gateway, library, or service that lacks EdDSA support:

- Pinpoint whether support is missing at the profile, JOSE layer, crypto provider, key import, or KMS/HSM.
- Document the exact component, version, curve, and missing operation (sign, verify, JWK, rotation).
- Evaluate upgrading or replacing the component.
- If a different algorithm must be used temporarily, create separate configs and properly typed keys for that flow; never reuse keys across mismatched types.
- Re-run the end-to-end matrix after making changes.

A "does not support EdDSA" report must be specific: not supporting JWS `EdDSA`, lacking Ed448, failing to import OKP JWKs, or being unable to sign inside KMS are distinct issues.

## 9. Common Risks and Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Writing `alg: Ed25519` instead of `EdDSA` | Incorrect JWA algorithm name | Use `alg: EdDSA`; curve belongs in the key's `crv` |
| Confusing `kty: EC` with `kty: OKP` | Invalid JWK or import failure | Use `kty: OKP`, `crv: Ed25519/Ed448` |
| Assuming every library supports Ed448 | Production may fail to import or verify | Test each curve and each operation individually |
| Using Ed25519ph/Ed448ph as JWS EdDSA | The two profiles are not equivalent | Use standard PureEdDSA per RFC 8037 |
| Putting private `d` into public JWKS | Leaks token signing capability | Publish only public `x`; protect private key |
| Trusting `kid` or key URLs from headers | Can select an attacker's key or cause SSRF | Look up keys in a trustedly configured set |
| Not binding `alg` to `crv` | Configuration confusion and verifying wrong profile | Allowlist algorithms and validate curves |
| Assuming EdDSA signatures are ECDSA DER | Wrong format and length | Use JWS-compliant octet signatures, no DER conversion |
| Testing sign/verify only within one library | Misses cross-library compatibility bugs | Run cross signer-verifier tests |
| Checking only the library, skipping gateway/KMS | Production flow still fails | Test every component along the path |
| Assuming deterministic signatures prevent replay | Bearer tokens can still be reused | Use TTL, audience, and suitable session controls |
| Ignoring compliance policy | Algorithm might be disallowed in the environment | Verify actual certifications and operating modes |

## 10. How to Decide Whether EdDSA Can Be Used

You can follow this decision flow:

```mermaid
flowchart TD
    A[Want to use EdDSA for JWT] --> B{Does protocol profile permit EdDSA?}
    B -->|No| X[Do not enable; review profile or permitted options]
    B -->|Yes| C{Do issuer and verifiers support the same curve?}
    C -->|No| Y[Upgrade or choose a governed compatibility path]
    C -->|Yes| D{Do JOSE and crypto provider support sign/verify?}
    D -->|No| Z[Replace/upgrade component]
    D -->|Yes| E{Do JWK, JWKS, KMS, and gateway work end-to-end?}
    E -->|No| W[Complete key integration and testing]
    E -->|Yes| F{Do cross-tests and negative tests PASS?}
    F -->|No| V[Fix compatibility or policy issues]
    F -->|Yes| G[Deploy with rotation and monitoring]
```

Before deciding, answer:

- Which profile governs the JWT/JWS?
- Is only Ed25519 required or is Ed448 needed?
- Who signs, who verifies, and who manages public keys?
- Does the JOSE library support `EdDSA` for both sign and verify?
- Do the crypto provider and KMS/HSM provide the required operations?
- Have all gateways and verifiers passed cross-testing?
- Are rotation, rollback, and key-incident procedures ready?

If support has not been proven in a critical component, the proper status is **not ready for deployment**. Document gaps and needed evidence clearly instead of guessing from library names.

## 11. Common Misconceptions

**"Ed25519 is the JWS `alg` value."** False. JWA uses `alg: EdDSA`; JWK uses `crv: Ed25519` or `Ed448`.

**"A library supporting Ed25519 definitely supports EdDSA JWTs."** False. It might support only the cryptographic primitive without supporting JWS, JWK, or the proper key configurations.

**"Supporting EdDSA means supporting Ed448 as well."** False. Each curve and operation must be verified separately.

**"EdDSA uses SHA-256 because JWT has a 256 signature."** False. Ed25519 uses SHA-512 internally; Ed448 uses SHAKE256. The JWA name `EdDSA` carries no hash suffix like ES256.

**"EdDSA and ECDSA are both elliptic curve, so their signatures share the same format."** False. ECDSA in JWS has raw R||S scaled to curve width; EdDSA has its own octet signature format per RFC 8032/8037.

**"Deterministic signing means tokens cannot be replayed."** False. Determinism only describes signing output for identical inputs; replay is a token and session management concern.

**"If an RFC permits it, every product must support it."** False. Profiles, libraries, providers, KMS, gateways, and organizational policies can all restrict algorithms.

## 12. Self-Check Questions

1. In JWS, what is the `alg` value for EdDSA and which JWK field indicates Ed25519 vs. Ed448?
2. How do Ed25519 and Ed448 differ in public key length, private seed length, and signature length?
3. Why must Ed25519ph not be treated as equivalent to JWS `EdDSA`?
4. Why might a library with Ed25519 primitives not necessarily support signing JWTs?
5. If a system claims EdDSA support yet a gateway cannot verify tokens, which layers should be inspected?
6. Why must you run cross-tests between independent signers and verifiers?
7. Which OKP key fields may appear in a public JWKS? Which field must remain secret?
8. Why verify Ed448 separately instead of inferring it from Ed25519?
9. Do deterministic signatures solve token replay or revocation?

## 13. Standards and References

- [RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://www.rfc-editor.org/rfc/rfc8032), defining Ed25519, Ed448, signatures, and prehash variants.
- [RFC 8037 — CFRG Elliptic Curve Diffie-Hellman (ECDH) and Signatures in JOSE](https://www.rfc-editor.org/rfc/rfc8037), especially EdDSA in JWS and OKP JWKs.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515), JWS Compact structure and signing input.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517), JWK/JWKS formats.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519), JWT structure and registered claims.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html), metadata publishing supported signing algorithms for each OIDC message type.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725), recommendations on algorithm allowlists, key management, and context verification.
