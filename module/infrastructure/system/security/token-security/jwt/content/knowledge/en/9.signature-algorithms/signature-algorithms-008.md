# Key Sizes, Curves, and Algorithm Compatibility Constraints

## 1. Why Must Key Sizes and Algorithms Be Evaluated Together?

In **Security - JSON Web Token (JWT)**, a JWS signature verifies properly only when the issuer and recipient agree on the algorithm, key type, cryptographic parameters, and data representation. A key of adequate size may still be unusable if it belongs to the wrong curve, wrong JWK type, or is incompatible with the algorithm in the protected header.

When selecting an algorithm, distinguish four concepts:

- **Key size:** the number of bits or bytes of an HMAC secret, RSA modulus, or curve key.
- **Security strength:** estimated difficulty of breaking the mechanism, usually expressed in bits of security; not necessarily equal to the key bit length.
- **Signature size:** the number of bytes of the MAC/signature placed in the JWS.
- **Compatibility:** whether profiles, libraries, providers, key formats, KMS/HSM, and all verifiers jointly support the algorithm.

For example, ES512 uses SHA-512 yet its curve is P-521; its JWS signature is 132 bytes. RS256 uses SHA-256 yet its signature length follows the RSA modulus, typically 256 bytes with a 2,048-bit key. HS256 produces a 32-byte MAC, yet the key must still be strongly generated and at least 32 bytes per JWA.

This lesson belongs to the **Signature Algorithms** chapter of the **Security - JSON Web Token (JWT)** module. Content applies to JWT/JWS in general, independent of programming language or framework.

## 2. Distinguishing Key Size, Entropy, and Signature Size

### 2.1. Key Size Alone Does Not Indicate Strength

A 64-character string can be 64 text bytes, 32 bytes after hex decoding, or roughly 48 bytes after Base64 decoding depending on representation. You must determine the **actual bytes fed into the algorithm**, not merely count characters in configuration.

For random keys, entropy depends on generation source and distribution. A 256-bit key drawn uniformly from a CSPRNG can carry ~256 bits of entropy; a 256-bit string derived from a weak password does not have that entropy level.

For asymmetric keys, the bit count of an RSA modulus or curve also does not equal bits of security. For instance, 2,048-bit RSA has an estimated security strength below 2,048 bits; P-256 has an estimated security strength of roughly 128 bits.

### 2.2. Signature Size Is a Distinct Metric

Signature size directly impacts total JWT size, yet cannot be used independently to infer security strength:

- HMAC: MAC signature equals the hash output length.
- RSA: signature length equals the RSA modulus length in bytes.
- ECDSA: JWS concatenates two fixed-width integers R and S.
- EdDSA: signature has fixed length per Ed25519 or Ed448 variant.

The signature segment in JWS Compact is also Base64URL-encoded, so its character length exceeds the raw signature byte count.

### 2.3. Never Increase Sizes to Patch Misconfigurations

Picking 4,096-bit RSA over 2,048-bit does not fix a verifier accepting unintended algorithms, loading public keys from untrusted sources, or ignoring audience. Likewise, using HS512 does not turn a weak password into a strong secret. Fix the actual root cause: keys, profiles, key sources, allowlists, or claims policies.

## 3. HMAC Key and Signature Sizes

### 3.1. Minimums per JWA

According to **RFC 7518, Section 3.2**, an HMAC key must be at least as long as the hash output length:

| Algorithm | Hash Function | MAC Length | Minimum Key per JWA |
| --- | --- | ---: | ---: |
| `HS256` | SHA-256 | 256 bits / 32 bytes | 256 bits / 32 bytes |
| `HS384` | SHA-384 | 384 bits / 48 bytes | 384 bits / 48 bytes |
| `HS512` | SHA-512 | 512 bits / 64 bytes | 512 bits / 64 bytes |

This requirement applies to actual key size. Systems should generate random keys with a CSPRNG of corresponding entropy, rather than using passwords, default strings, or password hashes as secrets.

### 3.2. Secret Length After Decoding

For example, an HS256 key consisting of 32 random bytes can be stored as:

| Representation | String Length | Decoded Bytes |
| --- | ---: | ---: |
| Hex | 64 characters | 32 bytes |
| Padded Base64 | 44 characters | 32 bytes |
| Unpadded Base64URL | 43 characters | 32 bytes |

Issuer and verifier must agree on the encoding. If one side uses the 32 decoded bytes while the other feeds the 43 Base64URL characters as UTF-8, both sides are effectively using two different keys.

### 3.3. HMAC Constraints

- Secret must meet HS256/384/512 byte length and have high entropy.
- Never use an RSA/EC/OKP public key as an HMAC secret.
- Every party holding the secret can compute valid MACs, so distributing the secret is distributing signing authority.
- Segregate secrets by issuer, environment, tenant, or purpose as required.
- If a secret is leaked, replace the key and handle affected tokens; upgrading hash from SHA-256 to SHA-512 does not fix secret compromise.

## 4. RSA Key Sizes and RS/PS Algorithms

### 4.1. RSA Modulus Sizes

JWA mandates RSA keys used with RS and PS algorithms to have a modulus of **at least 2,048 bits**:

| RSA Modulus | Modulus Length in Bytes | Binary RSA Signature | Unpadded Base64URL Signature |
| --- | ---: | ---: | ---: |
| 2,048 bits | 256 bytes | 256 bytes | 342 characters |
| 3,072 bits | 384 bytes | 384 bytes | 512 characters |
| 4,096 bits | 512 bytes | 512 bytes | 683 characters |

RSA signature length equals the number of bytes needed to hold the modulus, i.e., rounding modulus bits up to the nearest byte. For the sizes in the table, bit counts divide evenly by 8 so byte counts correspond exactly.

2,048 bits is the JWA minimum threshold, not necessarily sufficient for every protection lifetime. Policies may require 3,072 bits or more based on security margin, data longevity, performance, and organizational standards. Estimated security strengths for RSA do not equal modulus bits: for instance, 2,048-bit RSA is typically estimated around 112 bits of security, while 3,072-bit RSA is around 128 bits.

### 4.2. Which Key Type Do RS and PS Use?

`RS256`, `RS384`, `RS512` and `PS256`, `PS384`, `PS512` all use RSA key pairs:

- Private key to sign.
- Public key to verify.
- `n` as modulus and `e` as public exponent in an RSA JWK.

The difference between RS and PS lies in the signature scheme:

| Family | Scheme | Key Parameters |
| --- | --- | --- |
| RS | RSASSA-PKCS1-v1_5 | SHA-256/384/512 per suffix |
| PS | RSASSA-PSS | Matching SHA, MGF1 with same hash, and salt length per JWA |

An RS256 signature cannot be verified as PS256. Although both use RSA and SHA-256, padding and validation rules differ. The verifier must allowlist the exact `alg`.

### 4.3. RSA Size and Performance

Larger RSA keys generally lengthen signatures and increase computation cost, especially on the signing side. RSA verification can often be optimized thanks to common public exponents, yet real-world throughput still depends on libraries, hardware, KMS/HSM, and traffic patterns.

Do not pick the largest modulus mechanically. Choose a size permitted by policy that meets protection lifetimes and operates reliably across all issuers/verifiers.

## 5. ECDSA Curves and ES256/384/512 Constraints

### 5.1. Algorithm-to-Curve Mapping

JWA defines a fixed mapping:

| JWS Algorithm | JWK Curve | Hash Function | Coordinate Width |
| --- | --- | --- | ---: |
| `ES256` | `P-256` | SHA-256 | 32 bytes |
| `ES384` | `P-384` | SHA-384 | 48 bytes |
| `ES512` | `P-521` | SHA-512 | 66 bytes |

**ES512 uses P-521**, not a 512-bit curve. The algorithm name reflects the SHA-512 hash function; the curve mandated by JWA is P-521.

Estimated security strengths for these NIST curves are approximately 128 bits, 192 bits, and 256 bits respectively. These are security strength levels, not digest bit counts or signature byte counts.

### 5.2. ECDSA Signature Length in JWS

JWS represents an ECDSA signature by concatenating two integers R and S, each of fixed width per the curve:

| Algorithm | R | S | Raw R\|\|S Signature | Unpadded Base64URL |
| --- | ---: | ---: | ---: | ---: |
| ES256 | 32 bytes | 32 bytes | 64 bytes | 86 characters |
| ES384 | 48 bytes | 48 bytes | 96 bytes | 128 characters |
| ES512 | 66 bytes | 66 bytes | 132 bytes | 176 characters |

This is not ASN.1 DER format. If a cryptographic library returns DER, the JOSE layer must convert properly to fixed-width raw R||S when creating JWS, and convert back if a verification API only accepts DER.

### 5.3. Curves Must Not Be Swapped Arbitrarily

ES256 pairs strictly with P-256, ES384 with P-384, and ES512 with P-521 per JWA. Never use a P-384 key while declaring `alg: ES256`, even if the underlying library can compute ECDSA on that curve. The verifier must validate that the public key's actual curve matches the configured algorithm.

EC keys in JWK use `kty: EC` with `crv`, `x`, and `y`. The public point must be valid on the selected curve. Never accept arbitrary curves simply because a token supplies metadata.

## 6. EdDSA: Ed25519 and Ed448

### 6.1. Characteristics and Sizes

In JOSE, JWA uses `alg: EdDSA` for both Ed25519 and Ed448. The curve is identified inside the JWK via `crv`:

| Variant | JWK crv | Public Key | Private Seed | Signature |
| --- | --- | ---: | ---: | ---: |
| Ed25519 | Ed25519 | 32 bytes | 32 bytes | 64 bytes |
| Ed448 | Ed448 | 57 bytes | 57 bytes | 114 bytes |

Ed25519 uses SHA-512 inside the algorithm design; Ed448 uses SHAKE256. Never infer the hash function from `alg`, since JWA uses the single name `EdDSA` for both variants.

### 6.2. JWK and Key-Type Constraints

Ed25519 and Ed448 belong to JWK type `OKP` (Octet Key Pair), not `EC`:

| Property | Value |
| --- | --- |
| kty | OKP |
| crv | Ed25519 or Ed448 |
| x | Public key |
| d | Private seed; must not be published in public JWKS |
| JWS alg | EdDSA |

An EdDSA signature is an octet sequence per EdDSA formatting, neither ECDSA DER nor R||S. Never run ECDSA's DER conversion workflow on EdDSA.

### 6.3. Uneven Ecosystem Support

A system may support Ed25519 while lacking Ed448 support. Check individually:

- Does the JOSE library support JWS `EdDSA`?
- Does the crypto provider support the required curve variant?
- Can `OKP` JWKs be imported/exported in the right format?
- Can KMS/HSM sign using EdDSA keys?
- Can gateways and all verifiers verify the exact same variant?

Never treat Ed25519ph or Ed448ph as equivalent to standard EdDSA in JWS. You must use the exact profile specified by JWA/JOSE.

## 7. Summary Table of Sizes and Formats

| JWS alg | Key / JWK Type | Key Size or Primary Parameters | Binary Signature | JWS Signature Format |
| --- | --- | --- | ---: | --- |
| HS256 | Secret | Min 32 bytes, high entropy | 32 bytes | MAC bytes |
| HS384 | Secret | Min 48 bytes, high entropy | 48 bytes | MAC bytes |
| HS512 | Secret | Min 64 bytes, high entropy | 64 bytes | MAC bytes |
| RS256/384/512 | RSA | Min 2,048-bit modulus | Modulus size in bytes | RSA signature bytes |
| PS256/384/512 | RSA | Min 2,048-bit modulus | Modulus size in bytes | RSA-PSS signature bytes |
| ES256 | EC / P-256 | P-256 scalar and public point | 64 bytes | Raw R\|\|S |
| ES384 | EC / P-384 | P-384 scalar and public point | 96 bytes | Raw R\|\|S |
| ES512 | EC / P-521 | P-521 scalar and public point | 132 bytes | Raw R\|\|S |
| EdDSA / Ed25519 | OKP / Ed25519 | 32-byte seed/public key | 64 bytes | EdDSA signature octets |
| EdDSA / Ed448 | OKP / Ed448 | 57-byte seed/public key | 114 bytes | EdDSA signature octets |

This table aids size estimation and format verification. It does not replace evaluating entropy, security strength, key provenance, and policy.

## 8. Binding Algorithms to JWK and Key Metadata

### 8.1. JWK Type Must Match

| Algorithm Family | JWK kty | Primary Public Key Fields | Constraints |
| --- | --- | --- | --- |
| HS | No public JWK equivalent | Symmetric secret | Never publish secret in JWKS |
| RS/PS | RSA | n, e | Sufficiently large modulus; right issuer and alg |
| ES | EC | crv, x, y | Curve matches algorithm exactly |
| EdDSA | OKP | crv, x | Exact Ed25519/Ed448 variant |

JWKs may carry metadata such as `kid`, `use`, `key_ops`, and `alg`. These fields assist selection and restrict usage, yet the verifier still requires its own trust policy. `alg` inside a JWK or JWT does not prove a key is valid on its own.

### 8.2. Per-Algorithm Bindings

~~~text
HS256 -> HMAC secret, key >= 32 bytes
RS256 -> RSA key, modulus >= 2048 bits
PS256 -> RSA key, modulus >= 2048 bits, PSS parameters per JWA
ES256 -> EC key on P-256
EdDSA -> OKP key on Ed25519 or Ed448
~~~

Do not reuse one key across multiple algorithms simply because they share a mathematical family. For instance, an RSA key can mathematically participate in both RS and PS, yet systems should bind a key ID to its permitted algorithm/purpose and avoid cross-algorithm key reuse unless policy requires it. This lowers algorithm-confusion risk and simplifies rotation/audits.

### 8.3. `kid` and Key Sources

`kid` is solely an identifier for looking up a key in a trustedly configured key set. The verifier should:

1. Identify the issuer per allowed policy.
2. Look up `kid` in that issuer's JWKS/key set.
3. Validate JWK type and curve/modulus.
4. Validate `alg` is allowlisted and matches key metadata.
5. Verify the signature.
6. Validate claims such as `iss`, `aud`, `exp`, `nbf`, and permissions.

Never use `kid` as an uncontrolled URL, file path, or query. Never fetch arbitrary `jku`/`x5u` supplied by an unauthenticated header.

## 9. Compatibility Layers to Verify

### 9.1. Protocol Profiles and Contracts

An algorithm appearing in an RFC is not guaranteed to be allowed by an integration profile. Verify:

- Does the JWT/JWS or OIDC profile allow this `alg`?
- Does the issuer publish the corresponding signing algorithm for the exact token type?
- Do clients, RPs, APIs, or partners configure matching allowlists?
- Do organizational policies or certifications restrict key size, curve, or algorithms?
- Are there legacy compatibility requirements?

In OpenID Connect, metadata properties advertising supported algorithms can vary across message types such as ID Token, UserInfo, or Request Object. Never infer support for all tokens from a single metadata field.

### 9.2. JOSE Library and Crypto Provider

Inspect the two layers separately:

| Layer | What to Confirm |
| --- | --- |
| JOSE/JWT library | Can it parse, sign, and verify JWS with the exact alg? Does it handle JWK/JWKS? |
| Crypto provider | Does it have the needed HMAC/RSA-PSS/ECDSA/EdDSA primitives and curves? |
| Key import/export | Does it properly understand PEM, DER, JWK, raw seed, or key handles? |
| Signature encoding | Does it handle RSA bytes, ECDSA raw R\|\|S, and EdDSA octets per standard? |
| Runtime/OS | Do the production runtime, provider, and container image support it? |

A crypto library supporting ECDSA does not imply the JOSE layer automatically converts DER to raw R||S. A provider supporting Ed25519 does not prove the JWT library supports `alg: EdDSA`.

### 9.3. KMS/HSM and Key Management

Verify exact capabilities of the key management service:

- HMAC: supports MAC creation with the exact SHA and key length?
- RSA: supports the exact modulus size and RSASSA-PKCS1-v1_5 or PSS?
- PSS: can MGF1 hash and salt length be configured per JWA?
- ECDSA: supports P-256/P-384/P-521 and expected output signature format?
- EdDSA: supports Ed25519/Ed448 signing and verification?
- Non-exportable keys: can the JOSE library integrate via key handles or remote signing APIs?

A KMS supporting RSA signing does not mean it supports PSS or every PSS parameter. An HSM supporting Ed25519 does not necessarily support Ed448.

### 9.4. Gateways, Proxies, and All Verifiers

Map the full path of a JWT:

~~~text
Issuer -> API Gateway -> Reverse Proxy -> Service A -> Service B
             |                              |
             +---------- JWKS --------------+
~~~

Every component capable of verifying tokens must jointly understand the algorithm, key type, curve, signature encoding, and policy. A service supporting ES256 while the gateway supports only RS256 still causes requests to fail before reaching the service.

## 10. Common Compatibility Errors

| Error | Cause | Fix |
| --- | --- | --- |
| HS256 reports key too short | Actual decoded secret is under 32 bytes | Check encoding and regenerate a sufficiently long random key |
| HS512 using a 32-byte secret | Fails JWA's 64-byte minimum | Generate a new high-entropy 64-byte secret |
| RS/PS rejected | RSA modulus under 2,048 bits or wrong key | Check modulus and key pair |
| RS256 fails verification as PS256 | PKCS#1 v1.5 scheme differs from PSS | Configure exact alg and parameters |
| ES256 with a P-384 key | Curve mismatches algorithm | Use P-256 or pick the matching algorithm/profile |
| ES512 configured with P-512 | Confused SHA-512 suffix with curve | ES512 uses P-521 |
| Wrong ECDSA signature length | Put DER into JWS instead of raw R\|\|S | Convert properly per JWA or use a JOSE library |
| EdDSA key import fails | Confused kty EC with kty OKP, wrong crv, or provider | Use OKP JWK and confirm variant |
| Ed25519 works, Ed448 fails | Only one curve supported | Verify Ed448 separately at every layer |
| Valid signature yet verifier rejects | Allowlist, issuer, audience, or key mapping mismatch | Separate cryptographic errors from policy errors |
| Gateway and service produce different results | Differing library versions, providers, JWKS cache, or policy | Cross-test and standardize configurations |

## 11. Compatibility Evaluation and Testing Workflow

### 11.1. Building an Algorithm Matrix

For each algorithm under consideration, specify:

| Item | Value to Confirm |
| --- | --- |
| JWS alg | Exact value |
| Key type | Secret, RSA, EC, or OKP |
| Key size/curve | Mandatory length or curve |
| Hash/padding | SHA, PKCS#1 v1.5, PSS, ECDSA, or EdDSA |
| Signature encoding | MAC bytes, RSA bytes, raw R\|\|S, or EdDSA octets |
| JWK metadata | kty, crv, n, e, x, y, kid |
| Profile | Whether the algorithm is permitted by the protocol |
| Implementations | JOSE library, crypto provider, KMS/HSM |
| Verifiers | Gateways, APIs, partners, and intermediate services |

### 11.2. Positive Testing

1. Generate/import keys of the exact type and size.
2. Sign tokens using the actual issuer.
3. Verify tokens using an independent library.
4. Test JWK/JWKS and key selection by `kid`.
5. Check signature length after Base64URL decoding.
6. Test rotation: new public key distributed before issuer signs with the new private key.
7. Execute on production runtime, container, KMS/HSM, and gateways.

### 11.3. Negative Testing

- Modify header or payload: signature must fail.
- Use mismatched or untrusted key: must fail.
- Declare an `alg` outside the allowlist: must be rejected.
- Use a curve mismatched with ES256/384/512: must be rejected.
- Use an RSA key under 2,048 bits for RS/PS: must not be configured to accept.
- Use ECDSA DER in JWS instead of raw R||S: must be rejected.
- Send Ed448 to a verifier supporting only Ed25519: must fail in a controlled way without fallback.
- Send expired, wrong-issuer, or wrong-audience tokens: must be rejected even with a valid signature.

### 11.4. Benchmarking in Realistic Environments

Measure sign/verify latency, throughput, p95/p99 latency, CPU, memory, JWT size, KMS/HSM latency, and JWKS refresh overhead. Run using the exact libraries, providers, runtime, and hardware targeted for production.

Never rely on an isolated primitive benchmark to declare a system production-ready. The end-to-end path also includes caching, networking, key lookup, JSON parsing, and claims validation.

## 12. Constraint-Driven Algorithm Selection Workflow

~~~mermaid
flowchart TD
    A[Identify issuers and verifiers] --> B{Are verifiers allowed to sign?}
    B -->|Yes| C{Is HMAC secret high-entropy and securely distributed?}
    C -->|Yes| D[Evaluate HMAC]
    C -->|No| E[Evaluate asymmetric signatures]
    B -->|No| E
    E --> F{Which algorithms does profile allow?}
    F --> G[Pick RSA / EC / OKP per policy]
    G --> H{Do key size and curve match JWA?}
    H -->|No| I[Reselect key or algorithm]
    H -->|Yes| J{Do JOSE, provider, KMS, and verifiers support it?}
    J -->|No| K[Upgrade or choose compatible option]
    J -->|Yes| L[Cross-test and rotation]
    D --> L
    I --> L
    K --> L
    L --> M[Deploy with monitoring]
~~~

Decision sequence:

1. Determine signing and verification authorities for each component.
2. Identify the protocol profile and permitted algorithm list.
3. Select the key type and algorithm matching the trust model.
4. Verify key size, entropy, and curve per JWA.
5. Verify JWK format, signature encoding, and key sources.
6. Verify libraries, providers, KMS/HSM, gateways, and all verifiers.
7. Run test vectors, cross-tests, negative tests, and benchmarks.
8. Finalize rotation, revocation, rollback, and monitoring.

If a critical layer lacks support, the appropriate status is **not ready**. Never relax the allowlist or drop key-type checks just to make tokens "work."

## 13. Pre-Production Checklist

- [ ] Identified issuers, verifiers, trust boundaries, and signing authorities.
- [ ] Selected an `alg` permitted by profile and policy.
- [ ] HMAC secret has high entropy and at least 32/48/64 bytes for HS256/384/512.
- [ ] RSA modulus is at least 2,048 bits and satisfies policy.
- [ ] ES256/384/512 use exact P-256/P-384/P-521 curves.
- [ ] EdDSA uses exact OKP Ed25519/Ed448 with each variant individually verified.
- [ ] `kty`, `crv`, `alg`, `kid`, and key purpose match one another.
- [ ] Signature encoding conforms to JWS.
- [ ] Private key/secret protected inside a key management system.
- [ ] Public JWKS comes from a trusted issuer/endpoint.
- [ ] JOSE library, crypto provider, KMS/HSM, gateways, and all verifiers verified.
- [ ] Test vectors and cross signer-verifier tests executed.
- [ ] Tested tokens with invalid signatures, wrong keys, wrong algorithms, and invalid claims.
- [ ] Plans in place for rotation, overlap, revocation, and key compromise response.
- [ ] Benchmarked in a production-like environment.

## 14. Common Misconceptions

**"Key size equals security strength."** False. 2,048-bit RSA has an estimated ~112-bit security strength; P-256 has ~128-bit security strength.

**"ES512 uses a 512-bit curve."** False. ES512 uses P-521 and SHA-512.

**"Longer signatures are always more secure."** False. Signature length depends on algorithm and encoding; it never substitutes for entropy, key custody, or verifier policy.

**"All RSA algorithms use the same padding."** False. RSASSA-PKCS1-v1_5 and RSASSA-PSS differ.

**"EdDSA has only one key size."** False. Ed25519 and Ed448 have different public key, seed, and signature sizes.

**"You can swap curves without changing the algorithm."** False. JWA maps ES256/384/512 to specific curves.

**"A library supporting the primitive means the system supports JWS."** False. You must still check JOSE, JWK, providers, KMS/HSM, and every verifier.

**"Public keys are not secret so any source can be used."** False. Provenance and integrity of the public key determine whom the verifier trusts.

## 15. Self-Check Questions

1. Distinguish key size, entropy, security strength, and signature size.
2. How many minimum secret bytes do HS256, HS384, and HS512 require?
3. Why does an RS256 signature equal the RSA modulus size in bytes?
4. RS256 and PS256 use the same key type; where do they differ?
5. Why does ES512 use P-521? How many bytes is a JWS ES512 signature?
6. Distinguish EC and OKP JWKs; which public key fields does each contain?
7. Why cannot Ed448 support be inferred from a library supporting Ed25519?
8. Which layers must be checked before rolling out an algorithm in production?
9. If a signature is valid yet the audience is wrong, how must the verifier handle it?
10. Why does increasing key size fail to fix untrusted JWKS sources or overly broad allowlists?

## 16. Standards and References

- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104), HMAC structure and key processing.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515), JWS Compact, signing input, and signatures.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517), key types and JWK/JWKS metadata.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518), Sections 3.2 to 3.5 covering HS, RS, ES, PS.
- [RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://www.rfc-editor.org/rfc/rfc8032), Ed25519 and Ed448.
- [RFC 8037 — CFRG Elliptic Curve Diffie-Hellman (ECDH) and Signatures in JOSE](https://www.rfc-editor.org/rfc/rfc8037), EdDSA and OKP in JOSE.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725), recommendations on algorithm selection, key binding, and token verification.
- [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final), key management guidance and comparable security strengths.
