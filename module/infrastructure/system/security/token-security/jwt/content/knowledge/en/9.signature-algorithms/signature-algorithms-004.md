# ECDSA and the ES256, ES384, ES512 Algorithm Family

## 1. ECDSA in the JWT Ecosystem

In **Security - JSON Web Token (JWT)**, an issuer typically needs to sign tokens so recipients can verify integrity and issuing source. When tokens are represented per the **JSON Web Signature (JWS)** standard, the `ES256`, `ES384`, and `ES512` family uses **ECDSA (Elliptic Curve Digital Signature Algorithm)**: a digital signature algorithm based on elliptic curves.

ECDSA is a public-key mechanism:

- **Private key:** a secret integer `d`, used to generate signatures.
- **Public key:** a point on the curve `Q = dG`, used to verify signatures.
- A party holding only the public key can verify tokens but cannot forge new signatures corresponding to the private key under normal security conditions.

This model fits when one issuer emits JWTs for multiple independent APIs. The issuer keeps the private key; APIs obtain the public key from a trusted source for verification. Compared to HMAC, verifying APIs do not need to hold a secret that grants token issuance capability.

An ECDSA signature **does not encrypt the JWT**. In JWS Compact, header and payload are typically only Base64URL-encoded for representation, so anyone with the token can read the claims. If data must remain confidential, limit information placed in the token or use an appropriate encryption mechanism such as JWE.

This lesson belongs to the **Signature Algorithms** chapter of the **Security - JSON Web Token (JWT)** module. Scope covers ECDSA principles, JWA ES256/384/512 mappings, JWS signature formatting, key management, verification, and implementation pitfalls; content is independent of Java or any specific framework.

## 2. ECDSA Foundations

### 2.1. Elliptic Curves and Key Pairs

ECDSA operates over an elliptic curve defined by mathematical parameters, a finite field, and a base point `G` of order `n`. Conceptually:

- `d`: the private key, an integer in the range `1 <= d < n`.
- `G`: the standardized generator point of the curve.
- `Q = dG`: the public key, i.e., scalar multiplication of point `G` by integer `d`.

Elliptic curve point multiplication is practically one-way: knowing `G` and `Q` does not enable finding `d` when the curve and key size are securely chosen. Security depends on picking the right curve, proper key generation, and protecting the private key.

### 2.2. How Signatures Are Created

Given message `M`, hash function `H`, private key `d`, generator point `G`, and order `n`, the conceptual ECDSA signing procedure is:

```text
z = integer derived from H(M)
choose secret nonce k, where 1 <= k < n
R = kG
r = x-coordinate(R) mod n
s = k^(-1) * (z + r*d) mod n

signature = (r, s)
```

If `r = 0` or `s = 0`, a different nonce must be chosen and the calculation repeated. The nonce `k` is a secret ephemeral value used per signature. **Never reuse a nonce or generate a predictable/biased nonce**: if the same `k` is used to sign two different messages, an attacker can recover the private key from the signatures.

### 2.3. How Signatures Are Verified

The verifier receives the message, signature `(r,s)`, and public key `Q`. After validating `1 <= r,s < n`, the conceptual procedure is:

```text
z  = integer derived from H(M)
w  = s^(-1) mod n
u1 = z*w mod n
u2 = r*w mod n
X  = u1*G + u2*Q
v  = x-coordinate(X) mod n

signature is valid when v == r
```

This is a mathematical description for understanding principles, not instructions to hand-write cryptographic primitives. A trusted cryptographic library must handle full point validation, range checks, modular arithmetic, and implementation details.

## 3. ES256, ES384, and ES512 per JWA

**JSON Web Algorithms (JWA), RFC 7518, Section 3.4** defines the ECDSA family for JWS as follows:

| `alg` Value | Elliptic Curve | Hash Function | Width of Each Integer `R` or `S` |
| --- | --- | --- | --- |
| `ES256` | NIST P-256 (secp256r1) | SHA-256 | 32 bytes |
| `ES384` | NIST P-384 (secp384r1) | SHA-384 | 48 bytes |
| `ES512` | NIST P-521 (secp521r1) | SHA-512 | 66 bytes |

**ES512 uses curve P-521**, not a 512-bit curve. The name ES512 reflects the use of the SHA-512 hash function; the corresponding curve specified by JWA is P-521.

### 3.1. Signature Size

Each ECDSA signature consists of two integers, `R` and `S`. JWS specifies that each integer is represented as a fixed-width byte sequence matching the curve's coordinate width, then concatenated:

```text
signature = I2OSP(R, coordinateWidth)
         || I2OSP(S, coordinateWidth)
```

Here `I2OSP` converts an unsigned integer into a fixed-width big-endian byte string; `||` denotes byte concatenation.

| Algorithm | Width of R | Width of S | Binary Signature R \|\| S | Unpadded Base64URL |
| --- | ---: | ---: | ---: | ---: |
| `ES256` | 32 bytes | 32 bytes | 64 bytes | 86 characters |
| `ES384` | 48 bytes | 48 bytes | 96 bytes | 128 characters |
| `ES512` | 66 bytes | 66 bytes | 132 bytes | 176 characters |

Integers are encoded at fixed width, so leading `0x00` bytes must be prepended if a value takes fewer bytes than the required width. For P-521, each coordinate requires 66 bytes even though the curve is 521 bits; unused high-order bits must be handled according to the standard's encoding rules.

### 3.2. Signature Length Is Not Digest Length

The suffix in the algorithm name indicates the hash function used:

- ES256: SHA-256 produces a 32-byte digest.
- ES384: SHA-384 produces a 48-byte digest.
- ES512: SHA-512 produces a 64-byte digest.

However, the JWS signature length is determined by the curve's coordinate width and always contains two parts, R and S. Consequently, an ES512 signature is 132 bytes long, not 64 bytes. You cannot take the digest length as the signature size.

## 4. ECDSA Signature Format in JWS: R || S

### 4.1. JWS Uses Fixed Binary Representation

A crucial detail when integrating ECDSA with JWT is that **JWS does not store signatures in ASN.1 DER format**. JWS requires concatenating the two integers R and S into a fixed-length byte sequence:

```text
R = fixed-width unsigned big-endian integer
S = fixed-width unsigned big-endian integer
JWS signature bytes = R || S
```

Example with ES256:

```text
R: 32 bytes
S: 32 bytes
signature: 64 bytes
JWS segment: BASE64URL(signature)
```

Many general-purpose cryptographic APIs return ECDSA signatures in **ASN.1 DER** format, typically a SEQUENCE containing two INTEGERs. DER is a structured, variable-length format; positive integers whose highest bit is 1 may require a leading `0x00` byte for sign representation. Therefore, DER cannot be placed directly into the JWS signature segment.

When using an API that returns DER, the JOSE integration layer must:

1. Strictly parse DER per ASN.1 to extract the two integers R and S.
2. Validate that they are non-negative integers within the curve's valid range.
3. Encode R and S as two unsigned, big-endian byte strings of exact fixed width.
4. Concatenate R with S, then Base64URL-encode to produce the JWS signature segment.

When verifying, the conversion runs in reverse if the crypto library only accepts DER: Base64URL-decode, split R/S by width, build the representation required by the API, and verify using the matching curve and hash function. Dedicated JOSE libraries usually handle this conversion automatically.

### 4.2. Example of DER vs. Raw Signature Bugs

Suppose an API returns a DER-encoded ES256 signature structured as:

```text
SEQUENCE {
  INTEGER R
  INTEGER S
}
```

The DER length varies depending on how the INTEGERs are encoded. JWS, meanwhile, requires exactly 64 bytes for ES256. If the entire DER blob is Base64URL-encoded and assembled into a JWT, a JWA-compliant verifier will reject it due to invalid signature format and length.

This is one of the most frequent interoperability bugs when manually wiring a general ECDSA library to JOSE formatting. Always verify whether an API returns **DER or raw R||S**, rather than looking only at the label "ECDSA signature."

## 5. How ECDSA Is Used to Sign a JWT

### 5.1. The Three Parts of JWS Compact

A signed JWT in JWS Compact format consists of:

```text
BASE64URL(UTF8(protectedHeaderJSON))
.
BASE64URL(UTF8(payloadJSON))
.
BASE64URL(signatureBytes)
```

Example protected header before encoding:

```json
{
  "alg": "ES256",
  "typ": "JWT",
  "kid": "issuer-ec-signing-2026-11"
}
```

Example payload before encoding:

```json
{
  "iss": "https://identity.example",
  "sub": "user-123",
  "aud": "orders-api",
  "iat": 1893452400,
  "exp": 1893456000
}
```

This is illustrative data. `iat` and `exp` are **NumericDate**, measured in seconds from the Unix epoch. `kid` is a key identifier; `typ` helps distinguish token types. The header remains unauthenticated data until the signature is valid.

Base64URL is a URL-safe data representation, not confidential encryption. Anyone possessing the JWT can still decode the header and payload to read their contents.

### 5.2. Signing Input

JWS signs the exact byte sequence formed from the first two encoded segments:

```text
header64  = BASE64URL(UTF8(protectedHeaderJSON))
payload64 = BASE64URL(UTF8(payloadJSON))

signingInput = ASCII(header64 + "." + payload64)
```

Example signing ES256:

```text
(R, S) = ECDSA_SIGN(
    privateKey_P256,
    signingInput,
    SHA-256
)

signatureBytes = I2OSP(R, 32) || I2OSP(S, 32)
signature64 = BASE64URL(signatureBytes)

jwt = header64 + "." + payload64 + "." + signature64
```

For ES384, use P-384/SHA-384 and a 48-byte width for R and S. For ES512, use P-521/SHA-512 and a 66-byte width for each integer.

```mermaid
flowchart TD
    H[Protected header JSON] --> HE[UTF-8 and Base64URL]
    P[Payload JSON] --> PE[UTF-8 and Base64URL]
    HE --> I[header64.payload64]
    PE --> I
    I --> S[ECDSA with matching curve and SHA]
    K[EC private key] --> S
    N[Secure nonce per signing] --> S
    S --> RS[Two integers R and S]
    RS --> RAW[Fixed-width R || S]
    RAW --> B[Base64URL signature]
    I --> T[Three-segment JWT]
    B --> T
```

### 5.3. Why Must the Signing Input Be Preserved Verbatim?

JSON field order, whitespace, escaping, and number formatting can change the bytes of the header or payload. Therefore, the verifier must use the **verbatim first two Base64URL segments** of the token to construct the signing input; never parse JSON and re-serialize it to reconstruct the signed string.

If the payload is altered, the signing input changes and the old ECDSA signature becomes invalid. A party holding only the public key cannot generate a new signature for forged contents.

## 6. Issuing and Verifying JWTs with ECDSA

### 6.1. Issuance Workflow

1. Choose the algorithm from issuer configuration, e.g., ES256; never let the token dictate the signing algorithm.
2. Fetch a private key on the right curve per JWA: P-256 for ES256, P-384 for ES384, P-521 for ES512.
3. Build the header with the fixed `alg` and matching `kid`.
4. Build necessary claims such as `iss`, `sub`, `aud`, `iat`, `exp`, and minimal permissions.
5. Construct the signing input from the two Base64URL segments.
6. Sign using ECDSA with the corresponding hash function and a securely generated nonce.
7. Convert the result into raw R||S of exact JWA width, Base64URL-encode, and assemble the JWT.

Pseudocode:

```text
function issueJwt(claims, signerConfig):
    require signerConfig.algorithm in {ES256, ES384, ES512}
    require signerConfig.privateKey.curve ==
            curveFor(signerConfig.algorithm)

    header = {
        "alg": signerConfig.algorithm,
        "typ": "JWT",
        "kid": signerConfig.keyId
    }

    header64 = BASE64URL(UTF8(JSON_SERIALIZE(header)))
    payload64 = BASE64URL(UTF8(JSON_SERIALIZE(claims)))
    signingInput = ASCII(header64 + "." + payload64)

    (R, S) = ECDSA_SIGN(
        signerConfig.privateKey,
        signingInput,
        hashFor(signerConfig.algorithm),
        secureNonceGeneration
    )

    width = coordinateWidth(signerConfig.algorithm)
    rawSignature = I2OSP(R, width) || I2OSP(S, width)

    return header64 + "." + payload64 + "." + BASE64URL(rawSignature)
```

This pseudocode describes formatting logic, not a recommendation to implement ECDSA or nonce generation manually.

### 6.2. Verification Workflow

1. Enforce token size limits and parse JWS Compact into exactly three segments.
2. Parse the protected header while treating it as unauthenticated data. Confirm `alg` is in the verifier's allowlist.
3. Determine the exact curve matching the algorithm and locate the public key from the trusted key set for the issuer.
4. Verify that the public key is a valid point on the right curve; verify `kid`, issuer, intended usage, and allowed algorithm.
5. Build the signing input from the verbatim `header64.payload64`.
6. Base64URL-decode the signature; verify the exact length is 64, 96, or 132 bytes depending on the algorithm.
7. Split R and S, validate ranges, then verify ECDSA with the matching curve and SHA hash.
8. Only after the signature passes should claims be checked and access granted.

Pseudocode:

```text
function verifyJwt(token, policy, trustedKeySet):
    (header64, payload64, signature64) = parseThreeSegmentsStrictly(token)
    header = parseProtectedHeader(BASE64URL_DECODE(header64))

    require header.alg in policy.allowedAlgorithms
    require header.alg in {ES256, ES384, ES512}
    require no unsupported critical header parameters

    curve = curveFor(header.alg)
    publicKey = trustedKeySet.find(
        issuer = policy.expectedIssuer,
        kid = header.kid,
        algorithm = header.alg
    )

    require publicKey exists
    require publicKey.type == EC
    require publicKey.curve == curve
    require publicKey is trusted for this issuer and purpose
    require publicKey is a valid point on curve

    rawSignature = BASE64URL_DECODE(signature64)
    width = coordinateWidth(header.alg)
    require length(rawSignature) == 2 * width

    R = OS2IP(rawSignature[0:width])
    S = OS2IP(rawSignature[width:2*width])
    require 1 <= R < curve.order
    require 1 <= S < curve.order

    signingInput = ASCII(header64 + "." + payload64)
    require ECDSA_VERIFY(
        publicKey,
        signingInput,
        (R, S),
        hashFor(header.alg)
    )

    claims = parseAndValidateJson(BASE64URL_DECODE(payload64))
    require claims.iss == policy.expectedIssuer
    require claims.aud contains policy.expectedAudience
    require claims.exp is valid and now < claims.exp
    require claims.nbf absent or now >= claims.nbf
    require token type, subject, scopes and other policy checks pass

    return claims
```

This pseudocode describes the key checks. In real implementations, use a vetted JOSE/JWT library to handle Base64URL, JSON, curve point validation, raw signature conversion, and verification. If the token type requires `exp`, reject when absent; handle NumericDate in UTC seconds and allow only small clock skew per policy.

### 6.3. A Valid Signature Is Not Enough to Grant Access

| Check | Question | Rejection Examples |
| --- | --- | --- |
| ECDSA signature | Were the contents signed with the private key matching a trusted public key? | Tampered payload, invalid signature, or mismatched curve |
| `iss` | Which issuer emitted the token? | Untrusted issuer |
| `aud` | Which service is the token intended for? | Token intended for another API |
| `exp`, `nbf` | Is the token valid at the current time? | Expired or not yet effective |
| Token type | Is this the right credential type expected by the endpoint? | ID token used instead of access token |
| Scope/role | Is the subject authorized to perform the operation? | Missing permission to access resource |

For example, an ES256 token with a valid signature whose `aud` is `orders-api` must not be accepted at `billing-api` if that API requires its own audience.

## 7. EC Key Management and JWK/JWKS

### 7.1. Key Generation and Protection

- Generate keys using a trusted cryptographic library and secure randomness source; choose the exact curve mandated by JWA.
- Protect private keys in a suitable KMS, HSM, or secret manager; restrict signing permissions by least privilege.
- Never place private keys in source code, Git, logs, URLs, JWT payloads, or public configs.
- Segregate keys by environment, issuer, tenant, or purpose as required.
- Maintain rotation and response procedures for suspected private key compromise.
- Monitor signing activity and restrict which users/services can invoke the private key.

### 7.2. JWK for Elliptic Curve Keys

**JSON Web Key (JWK)** describes an EC key using these fields:

| Field | Meaning |
| --- | --- |
| `kty` | Key type, must be `EC` |
| `crv` | Curve name: `P-256`, `P-384`, or `P-521` |
| `x` | X-coordinate of the public point, Base64URLUInt |
| `y` | Y-coordinate of the public point, Base64URLUInt |
| `d` | Private key component; must never be published in public JWKS |
| `kid` | Key identifier |
| `use` | Usage, typically `sig` |
| `alg` | Intended algorithm, if present |

Illustrative public JWK example:

```json
{
  "kty": "EC",
  "crv": "P-256",
  "kid": "issuer-ec-signing-2026-11",
  "use": "sig",
  "alg": "ES256",
  "x": "<base64url-x-coordinate>",
  "y": "<base64url-y-coordinate>"
}
```

The coordinate values are placeholders only. A public JWK only needs `kty`, `crv`, `x`, `y` along with optional metadata. The `d` component is secret and must never appear in a public JWKS.

**JWKS (JSON Web Key Set)** is a collection of JWKs, usually published by the issuer at a trustedly configured HTTPS endpoint. The verifier must bind the key set to the right issuer; never let an unauthenticated header choose the URL for fetching public keys.

### 7.3. Key Rotation

A planned rotation workflow:

1. Create a new EC key pair on the right curve and protect the private key.
2. Publish the new public JWK in JWKS so verifiers have time to update.
3. During the transition window, retain both old and new public keys; the issuer switches to signing with the new private key and assigns the new `kid`.
4. Wait for tokens signed with the old key to expire, plus allowed clock skew/propagation delay.
5. Remove the old public key from verifiers/JWKS and handle the old private key per policy.

If a private key is compromised, stop trusting that key immediately, assess affected tokens, and revoke related sessions/tokens using system mechanisms. Creating a new key while continuing to accept the old public key does not stop an attacker from continuing to sign forged tokens.

### 7.4. Binding `kid`, Curve, and `alg`

`kid` is solely a lookup index. The verifier must bind the selected key to the issuer, purpose, curve, and algorithm:

- ES256 goes only with P-256.
- ES384 goes only with P-384.
- ES512 goes only with P-521.

Do not accept EC keys on arbitrary curves or switch to another curve simply because the token declares `alg`. Do not use `kid` as a file name/path or uncontrolled URL. Never fetch arbitrary `jku` or `x5u` from headers controlled by the token sender; doing so can lead to key substitution or SSRF.

## 8. Nonce, Randomness, and Implementation Safety

### 8.1. The ECDSA Nonce Is an Ephemeral Secret

The nonce `k` must be strictly protected as a single-use secret:

- Never reuse the same `k` across two messages.
- Never derive nonces from timestamps, predictable counters, regular PRNGs, or user-controlled data.
- Never allow nonces to have biased distributions or leak via logs, errors, memory, or timing channels.
- Use a nonce generation mechanism vetted by a cryptographic library.

If the same nonce `k` signs two different digests, the two signature equations allow solving for `k`, and subsequently computing the private key `d`. Consequently, a nonce flaw can completely break key security even when both hash algorithm and curve are strong.

### 8.2. Deterministic ECDSA per RFC 6979

RFC 6979 describes how to generate ECDSA nonces **deterministically** from the private key and digest using HMAC, eliminating per-signature reliance on a randomness source. This can mitigate weak-RNG risks when implemented properly, though it does not mean applications should write their own nonce generator.

Whether using random or deterministic nonces, use a trusted cryptographic library, protect the private key, and verify system interoperability. With PSS, a random salt plays a different role; do not confuse RSA-PSS salt with an ECDSA nonce.

### 8.3. Public Point Validation and Safe Implementation

The verifier must ensure the public key is a valid point on the right curve, not outside the finite field, and does not violate curve constraints. Standard libraries must check coordinates, point at infinity, R/S value bounds, and related conditions before accepting a signature.

Private-key operations must also resist side-channel leakage, especially timing and power analysis in observable environments. Do not implement point multiplication or modular arithmetic manually for business applications.

### 8.4. Non-Uniqueness of Signatures

Under certain ECDSA representations, if `(R,S)` is a valid signature then `(R, n-S)` can also be mathematically valid. Therefore, you should not assume each message has only a single unique signature string. Do not enforce custom low-S rules or signature normalization outside protocol specifications unless all parties agree; let the JOSE library handle standards compliance.

If the system needs revocation or anti-replay, rely on claims/session identifiers such as `jti`, session state, and expiration policies rather than hashing the raw JWT string to infer a unique signature identity.

## 9. Common Implementation Mistakes and Risks

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Using the wrong curve with `alg` | Incompatible signature or verifier picks wrong parameters | Bind ES256/P-256, ES384/P-384, ES512/P-521 |
| Confusing ES512 with a 512-bit curve | Misconfigured keys | Remember ES512 uses P-521 and SHA-512 |
| Sending DER instead of raw R\|\|S | JWS signature has wrong length/format | Convert ASN.1 DER to fixed-width R\|\|S |
| Splitting R/S with wrong width or signed integer | Signature fails to verify or data is misinterpreted | Use unsigned, big-endian integers of standard width |
| Reusing or predictable nonces | Can expose the private key | CSPRNG or standard deterministic nonce via a trusted library |
| Trusting `alg` declared by the token | Allows out-of-policy algorithms or algorithm confusion | Verifier-side algorithm allowlist |
| Accepting arbitrary public keys/curves | May verify with an attacker-controlled key | Select keys only from a trusted set and bind the curve |
| Skipping public point and R/S range validation | Can lead to verification bugs or implementation attacks | Use a standard library with strict input checks |
| Checking only signature, skipping claims | Expired or wrong-audience tokens are still accepted | Validate `iss`, `aud`, `exp`, `nbf`, token type, and permissions |
| Assuming signature makes payload secret | Claims remain readable from Base64URL | Keep sensitive data out of JWS; use JWE if needed |
| Assuming ECDSA inherently prevents replay | Valid bearer tokens can still be replayed | Short lifetimes, audience, revocation, and session controls |

### 9.1. Algorithm Confusion

Suppose a verifier expects only ES256, yet permits algorithms from multiple key families without checking key type. An attacker may try to make the system misinterpret key bytes or invoke an out-of-policy verification mechanism.

Mitigations:

1. Configure an algorithm allowlist at the verifier.
2. Bind the algorithm to the exact key type and curve.
3. Associate keys with issuer and intended purpose.
4. Never let an unauthenticated header choose the key source or verification mechanism.

### 9.2. The "Signature Must Always Be 64 Bytes in ES256" Bug

Some libraries return DER while others return raw R||S. If integrated with the wrong format, the signature may end up longer or shorter than 64 bytes and get rejected by the verifier. When diagnosing, check:

- Is the decoded signature segment exactly 64 bytes for ES256, 96 bytes for ES384, or 132 bytes for ES512?
- Were R and S split according to the exact width?
- Are the integers encoded unsigned, big-endian, with leading zero bytes added when needed?
- Is the signing input the verbatim `header64.payload64`?
- Does the key match the right curve and issuer?

Never work around this by skipping verification, accepting arbitrary curves, or truncating bytes to force the length.

## 10. When Should You Choose ES256, ES384, or ES512?

**Scenario A — One issuer needs to issue tokens for many APIs.** ECDSA fits the model where the issuer keeps the private key while APIs hold only the public key to verify. ES256 is often a pragmatic choice if policy allows and all parties support P-256.

**Scenario B — Policy mandates SHA-384 or SHA-512.** Choose ES384 or ES512 per JWA and confirm all verifiers support the matching curve, hash, and signature format.

**Scenario C — Wanting shorter signatures than RSA.** ECDSA with P-256 produces a 64-byte raw signature; P-384 is 96 bytes and P-521 is 132 bytes. This is typically smaller than a 2,048-bit RSA modulus signature (256 bytes), though performance and hardware/library support depend on the environment.

**Scenario D — Integrating with legacy systems that only support RSA.** RS/PS may be needed for compatibility. Never switch algorithms merely by editing `alg`; issuer and verifiers must jointly support the curve, keys, and signature representation.

**Scenario E — Needing consistent signatures for the same message.** Randomized ECDSA can produce different signatures. If deterministic nonces are needed, use an implementation supporting a standard method such as RFC 6979; never write custom nonce generation.

**Scenario F — Needing to hide the payload.** ES256/384/512 only sign data. Use JWE or a suitable encryption solution if claims must be confidential.

## 11. Common Misconceptions

**"ES512 uses a 512-bit curve."** False. JWA specifies that ES512 uses P-521 and SHA-512.

**"An ES256 signature is always 32 bytes because SHA-256 is 32 bytes."** False. The signature contains R and S, 32 bytes each, totaling 64 bytes.

**"DER and R||S are two ways of writing the same thing."** False. DER is a variable-length ASN.1 structure; JWS requires concatenating two fixed-width integers.

**"The same JWT signed with ECDSA always yields the same signature."** Not necessarily. With random nonces, the signature can differ across signing calls. Both can still be valid.

**"The nonce does not need protection because it is not the private key."** False. A reused or leaked ECDSA nonce can expose the private key.

**"Public keys can be fetched from any URL in the header."** False. Key sources must be trustedly configured and authenticated; unauthenticated headers must not drive arbitrary key loading.

**"A valid signature is enough for access."** False. You must validate issuer, audience, timestamps, token type, permissions, and API policy.

## 12. Self-Check Questions

1. How does ECDSA differ from RSA in key representation and signature generation mechanism?
2. Which curves and hash functions do ES256, ES384, and ES512 use?
3. Why does ES512 use P-521 even though the algorithm name ends in 512?
4. How does JWS represent an ECDSA signature as R||S? Why cannot DER be placed directly in the token?
5. Why must the ECDSA nonce be protected and never reused?
6. Should an ES256 token with a valid signature but the wrong `aud` be accepted?
7. Which fields does an EC public JWK require? Which field must never be published?
8. During rotation, why must verifiers receive the new public key before the issuer starts signing with the new private key?
9. Why should you not assume a message has only one valid ECDSA signature?

## 13. Standards and References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515), JWS Compact structure, signing input, and signature representation.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518), especially **Section 3.4** specifying ES256, ES384, ES512, and the R||S format.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517), EC key representation and JWKS.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519), JWT structure and registered claims.
- [RFC 6979 — Deterministic Usage of the Digital Signature Algorithm (DSA) and Elliptic Curve Digital Signature Algorithm (ECDSA)](https://www.rfc-editor.org/rfc/rfc6979), deterministic ECDSA nonce generation method.
- [FIPS 186-5 — Digital Signature Standard (DSS)](https://csrc.nist.gov/pubs/fips/186-5/final), digital signature standard and ECDSA.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725), recommendations on algorithm verification, key sources, and token context validation.
