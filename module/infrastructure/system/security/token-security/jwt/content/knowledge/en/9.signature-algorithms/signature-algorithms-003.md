# RSA-PSS and the PS256, PS384, PS512 Algorithm Family

## 1. RSA-PSS in the JWT Ecosystem

In **Security - JSON Web Token (JWT)**, a signed JWT is typically represented according to the **JSON Web Signature (JWS)** standard. The issuer signs data using a private key; the recipient uses the corresponding public key to verify. The `PS256`, `PS384`, and `PS512` algorithm family uses RSA with the **RSASSA-PSS** signature scheme and SHA-2 hash functions.

RSA-PSS is an asymmetric signature scheme:

- **The private key** is kept secret by the issuer and used to create signatures.
- **The public key** is distributed to trusted verifiers to check signatures.
- A party holding only the public key can verify valid signatures, but cannot forge new signatures corresponding to the private key under normal security conditions.

A defining characteristic of PSS is its use of a **random salt** during message encoding prior to the RSA primitive. Consequently, the same message, same private key, and same algorithm can produce different signatures on each signing invocation. The verifier can still verify them using the public key and the corresponding PSS parameters.

An RSA-PSS signature provides tamper detection and key-based source authenticity. It **does not encrypt JWT contents**. In JWS Compact, the header and payload are typically only encoded for representation with Base64URL, so anyone holding the token can read them. If data confidentiality is needed, design claims appropriately or use an encryption mechanism such as JWE.

This lesson belongs to the **Signature Algorithms** chapter of the **Security - JSON Web Token (JWT)** module. Content focuses on the RSA-PSS standard, JWA algorithm mappings, JWS format, key management, and secure verification; it is independent of Java or any specific framework.

## 2. What Is RSA-PSS?

### 2.1. RSA Is the Foundation, PSS Is the Signature Scheme

RSA is a public-key cryptosystem built on a mathematically related key pair:

- The public key comprises modulus `n` and public exponent `e`.
- The private key contains secret information needed to execute the signing operation, typically private exponent `d` and related RSA parameters.

Merely saying "signed with RSA" is insufficient to specify how a signature is generated and checked. A signature scheme also defines how the message is hashed, how the hash output is encoded, padding, and verification rules.

Two common RSA schemes in JWS are:

- **RSASSA-PKCS1-v1_5:** the `RS256`, `RS384`, `RS512` family.
- **RSASSA-PSS:** the `PS256`, `PS384`, `PS512` family.

They share the same RSA foundation, yet construct the input structure for the RSA operation differently. A signature created by RS256 cannot be verified as PS256, even though both use SHA-256 and the same RSA key pair.

### 2.2. EMSA-PSS Structure

In RSASSA-PSS, the message is hashed first. Then the **EMSA-PSS** scheme combines the digest with a random salt to produce an encoded message (`EM`). Conceptually, for message `M`, hash function `H`, salt `salt`, and digest length `hLen`:

```text
mHash = H(M)

M' = 0x00 00 00 00 00 00 00 00 || mHash || salt
H' = H(M')

DB = PS || 0x01 || salt
dbMask = MGF1(H', emLen - hLen - 1)
maskedDB = DB XOR dbMask
clear the leftmost unused bits of maskedDB's first octet

EM = maskedDB || H' || 0xBC
```

Where:

- `salt` is a random byte string whose length is dictated by the scheme configuration.
- `PS` is a sequence of `0x00` bytes of suitable length so the entire structure reaches the exact required size.
- `MGF1` (Mask Generation Function 1) generates a mask from the digest and requested length.
- After XORing, the unused leftmost bits in the first octet of `maskedDB` must be cleared according to `emBits`; this is part of EMSA-PSS encoding.
- `0x01` separates the padding from the salt.
- `0xBC` is the EMSA-PSS trailer byte.
- `emLen` is the encoded message length in bytes; per the standard, it is determined from the RSA modulus bit length minus one bit.

After building `EM`, the RSA operation with the private key produces the signature. Upon verification, the public key is used to recover the encoded message and check the PSS structure, digest, salt, and parameters per the standard.

This is a conceptual description of the structure. In actual implementations, never assemble padding, build masks, or execute RSA primitives manually. Use a vetted cryptographic/JOSE library to avoid bugs in details like lengths, unused bits, MGF1, and salt validation.

### 2.3. Why Does PSS Have a Random Salt?

The salt is a distinct component incorporated during PSS digest construction. It makes the signing process randomized:

1. A first signing run generates random salt A and a corresponding signature.
2. A second signing run on the same message and key generates random salt B.
3. When A differs from B, the resulting signature typically differs as well.
4. Both signatures verify successfully if created with the proper parameters.

The salt is neither a password nor a secret key and does not need to be kept secret. It is encoded inside the signature structure so the verifier can recover and validate it. The critical requirements are that the randomness source is secure and the salt length matches the active profile.

For PS algorithms in JWA, the salt length is fixed equal to the corresponding digest length. This enables independent systems to agree on parameters during signing and verification.

## 3. PS256, PS384, and PS512 per the JWA Standard

**JSON Web Algorithms (JWA), RFC 7518** defines three RSA-PSS algorithms for JWS:

| `alg` Value | Scheme | Hash Function | MGF | Salt Length |
| --- | --- | --- | --- | --- |
| `PS256` | RSASSA-PSS | SHA-256 | MGF1 with SHA-256 | 32 bytes |
| `PS384` | RSASSA-PSS | SHA-384 | MGF1 with SHA-384 | 48 bytes |
| `PS512` | RSASSA-PSS | SHA-512 | MGF1 with SHA-512 | 64 bytes |

These parameters are part of the JWA algorithm definition, not options for each party to pick independently. Specifically, MGF1 uses the same hash function as the main algorithm; the salt length equals the digest length; the trailer field uses the standard PSS value of `1` (trailing byte `0xBC`).

**RFC 7518, Section 3.5 requires an RSA key with a modulus size of at least 2,048 bits.** This is the minimum for JWA interoperability. Organizations may require larger sizes based on cryptographic policy, data protection lifetime, performance, and current security recommendations.

### 3.1. Signature Length Depends on the RSA Key

The suffixes `256`, `384`, and `512` indicate the hash function, not the RSA key bit length or signature length. An RSA signature has a length equal to the modulus size in bytes:

| RSA Modulus Size | Binary Signature | Unpadded Base64URL |
| --- | --- | --- |
| 2,048 bits | 256 bytes | 342 characters |
| 3,072 bits | 384 bytes | 512 characters |
| 4,096 bits | 512 bytes | 683 characters |

Thus, with the same 2,048-bit RSA key, PS256, PS384, and PS512 all produce 256-byte signatures. The internal digest and salt inside PSS differ, yet the final signature length is still dictated by the RSA modulus.

### 3.2. Parameter Table Must Match Between Both Sides

For verification to succeed, the issuer and verifier must agree on the full profile:

- Same scheme family: RSASSA-PSS.
- Same hash function: SHA-256, SHA-384, or SHA-512.
- Same mask generation function: MGF1.
- MGF1 using the same hash function as the corresponding PS algorithm.
- Salt length exactly equal to the digest byte length.
- Same RSA key pair and JWS signing input format.

A general-purpose PSS implementation may offer multiple choices for salt length or MGF1 hash. However, a JWS verifier must not freely accept arbitrary PSS configurations: it must adhere to the fixed parameters of PS256/PS384/PS512.

## 4. Distinguishing PS from RS

`RS256` and `PS256` both use RSA and SHA-256, but their padding/signature schemes differ:

| Criterion | RS256 | PS256 |
| --- | --- | --- |
| Scheme | RSASSA-PKCS1-v1_5 | RSASSA-PSS |
| Hash function | SHA-256 | SHA-256 |
| Padding/encoding | PKCS#1 v1.5 structure | PSS with MGF1 and salt |
| Random salt | No | Yes, 32 bytes per JWA |
| Determinism | Same key and message yield identical signature | New salt changes the signature across signing runs |
| Verification config | Must use RSASSA-PKCS1-v1_5 | Must use exact JWA PSS profile |

The other corresponding pairs follow the same principle:

- `RS384` and `PS384` both use SHA-384, but differ in scheme.
- `RS512` and `PS512` both use SHA-512, but differ in scheme.

PSS is designed with modern security properties and is often preferred in new systems when all parties fully support it. PKCS#1 v1.5 remains widely used for compatibility with legacy systems. Algorithm selection should consider policy, partner support, and operational requirements; you cannot rename `alg` while keeping an old signature.

## 5. Creating PS Signatures in JWS/JWT

### 5.1. JWS Compact Structure

Signed JWTs commonly use JWS Compact with three segments:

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
  "alg": "PS256",
  "typ": "JWT",
  "kid": "issuer-signing-2026-11"
}
```

Example payload before encoding:

```json
{
  "iss": "https://identity.example",
  "sub": "user-123",
  "aud": "payments-api",
  "iat": 1893452400,
  "exp": 1893456000
}
```

This is illustrative data. `iat` and `exp` are **NumericDate**, representing seconds from the Unix epoch in UTC. `kid` is the key identifier; `typ` helps distinguish token types. These header values are unauthenticated until the signature is valid.

Base64URL is solely a URL-safe byte representation, not confidential encryption. Anyone with the token can decode the header and payload to read claims.

### 5.2. Signing Input

JWS Compact builds the signing input by concatenating the verbatim first two Base64URL segments with a dot:

```text
header64 = BASE64URL(UTF8(protectedHeaderJSON))
payload64 = BASE64URL(UTF8(payloadJSON))

signingInput = ASCII(header64 + "." + payload64)
```

Then PS256 signs the signing input with the RSA private key:

```text
signatureBytes = RSASSA_PSS_SIGN(
    privateKey,
    signingInput,
    hash = SHA-256,
    maskGenerationFunction = MGF1(SHA-256),
    saltLength = 32
)

jwt = header64 + "." + payload64 + "." + BASE64URL(signatureBytes)
```

For PS384, use SHA-384, MGF1(SHA-384), and a 48-byte salt; for PS512, use SHA-512, MGF1(SHA-512), and a 64-byte salt.

**Do not sign the payload JSON alone** and do not sign an arbitrary JSON string after parsing. The dot and both Base64URL segments are part of the signed data. Field order, whitespace, or JSON escaping can alter the encoded bytes; therefore, the verifier must use the exact two original segments received.

```mermaid
flowchart TD
    H[Protected header JSON] --> HE[UTF-8 and Base64URL]
    P[Payload JSON] --> PE[UTF-8 and Base64URL]
    HE --> I[header64.payload64]
    PE --> I
    I --> S[RSASSA-PSS per PS profile]
    K[RSA private key] --> S
    R[Secure random salt] --> S
    S --> B[Base64URL signature]
    I --> T[Three-segment JWT]
    B --> T
```

### 5.3. Randomness and Verifiability

If an issuer signs the same JWT twice using PS256, the two signatures will typically differ due to different salts. This is expected PSS behavior. The verifier must not compare the signature against a stored value or expect identical signatures every time; it must perform standard verification on the received token.

Salt randomness does not make tokens expire automatically, does not prevent replay, and does not replace session management. A valid bearer token can still be replayed during its validity window if stolen.

## 6. Issuing and Verifying JWTs with RSA-PSS

### 6.1. Issuing with the Private Key

Issuance workflow:

1. Choose the algorithm from trusted issuer configuration, such as PS256.
2. Retrieve the RSA private key belonging to the right issuer and meeting the minimum key size.
3. Build the protected header with the selected `alg` and corresponding `kid`.
4. Build necessary claims: issuer, subject, audience, expiration, permissions, and minimal business data.
5. Base64URL-encode the header and payload, and assemble the signing input.
6. Sign with the exact JWA PSS profile, including hash, MGF1, and salt length.
7. Base64URL-encode the signature and assemble the three-segment token.

Pseudocode:

```text
function issueJwt(claims, signerConfig):
    require signerConfig.algorithm in {PS256, PS384, PS512}
    require signerConfig.privateKey.modulusBits >= 2048

    header = {
        "alg": signerConfig.algorithm,
        "typ": "JWT",
        "kid": signerConfig.keyId
    }

    header64 = BASE64URL(UTF8(JSON_SERIALIZE(header)))
    payload64 = BASE64URL(UTF8(JSON_SERIALIZE(claims)))
    signingInput = ASCII(header64 + "." + payload64)

    parameters = jwaPssParameters(signerConfig.algorithm)
    signature = RSA_PSS_SIGN(
        signerConfig.privateKey,
        signingInput,
        parameters,
        secureRandom
    )

    return header64 + "." + payload64 + "." + BASE64URL(signature)
```

The `jwaPssParameters` function in the pseudocode represents the fixed profile of PS256/384/512, not a function letting callers supply non-standard salt lengths or MGF1 hashes.

### 6.2. Verifying with the Public Key

The verifier must execute these steps:

1. Enforce token size limits and strictly parse JWS Compact into exactly three segments.
2. Parse the protected header as unauthenticated data. Verify `alg` is in the configured and supported allowlist.
3. Select the RSA public key from the issuer's trusted key set; use `kid` to look up within this set, never letting the header specify an arbitrary key source.
4. Bind the public key to the issuer, usage purpose, and permitted PS algorithm.
5. Construct the signing input from the verbatim `header64.payload64`.
6. Base64URL-decode the signature and verify using the exact PSS profile: hash, MGF1 with the same hash, and JWA salt length.
7. Only after signature verification succeeds should claims be used to check issuer, audience, expiration, token type, and permissions.

Pseudocode:

```text
function verifyJwt(token, policy, trustedKeySet):
    (header64, payload64, signature64) = parseThreeSegmentsStrictly(token)
    header = parseProtectedHeader(BASE64URL_DECODE(header64))

    require header.alg in policy.allowedAlgorithms
    require header.alg in {PS256, PS384, PS512}
    require no unsupported critical header parameters

    publicKey = trustedKeySet.find(
        issuer = policy.expectedIssuer,
        kid = header.kid,
        algorithm = header.alg
    )

    require publicKey exists
    require publicKey.type == RSA
    require publicKey.modulusBits >= 2048
    require publicKey is trusted for this issuer and algorithm

    signingInput = ASCII(header64 + "." + payload64)
    signature = BASE64URL_DECODE(signature64)
    parameters = jwaPssParameters(header.alg)

    require RSA_PSS_VERIFY(
        publicKey,
        signingInput,
        signature,
        parameters
    )

    claims = parseAndValidateJson(BASE64URL_DECODE(payload64))
    require claims.iss == policy.expectedIssuer
    require claims.aud contains policy.expectedAudience
    require claims.exp is valid and now < claims.exp
    require claims.nbf absent or now >= claims.nbf
    require token type, subject, scopes and other policy checks pass

    return claims
```

This pseudocode illustrates the sequence. A real system must handle NumericDate in UTC seconds, clock skew if permitted by policy, `aud` as string or array, malformed JSON or duplicate keys, lifetime bounds, and application-specific rules. If the token type mandates `exp`, reject the token when that claim is absent.

### 6.3. A Valid Signature Does Not Mean the Token Is Authorized

Cryptographic verification answers the question: was the token signed with the private key corresponding to a trusted public key, using the expected algorithm? It does not answer whether the token is meant for the current API or still valid.

| Check | Meaning | Rejection Examples |
| --- | --- | --- |
| PSS signature | Integrity and key-based signing origin | Tampered payload, invalid signature, disallowed algorithm |
| `iss` | Trusted issuer | Token issued by another issuer |
| `aud` | Intended recipient | Token intended for a different API |
| `exp`, `nbf` | Valid usage time window | Expired or not yet valid |
| Token type | Expected credential type | ID token used in place of an access token |
| Scope/role | Authorization to act | User lacks permission for the resource |

For example, a validly PS256-signed token with `aud: inventory-api` must be rejected by Billing API if the expected audience is `billing-api`.

## 7. RSA-PSS Key Management and JWKS

### 7.1. Key Generation and Protection

- Generate key pairs using a trusted cryptographic library and a Cryptographically Secure Pseudorandom Number Generator (CSPRNG).
- Use an RSA modulus of at least 2,048 bits per JWA; consider larger sizes based on policy and protection lifetime.
- Store private keys in a suitable KMS, HSM, or secret manager; restrict signing permissions according to least privilege.
- Never place private keys in source code, Git repositories, logs, URLs, JWT payloads, or public configurations.
- Segregate keys by environment, issuer, tenant, or purpose as needed to reduce blast radius.
- Control access, monitor signing operations, and prepare incident response procedures for suspected key compromise.

Public keys may be distributed more broadly than private keys, yet distribution must still ensure authenticity to the right issuer. If an attacker can substitute the public key trusted by a verifier, they can generate their own key pair and impersonate the issuer across affected verifiers.

### 7.2. JWK and JWKS

**JSON Web Key (JWK)** represents a cryptographic key as JSON. A public JWK for RSA typically includes:

| Field | Meaning |
| --- | --- |
| `kty` | Key type; `RSA` for RSA |
| `n` | RSA modulus in Base64URLUInt |
| `e` | Public exponent in Base64URLUInt |
| `kid` | Key identifier |
| `use` | Usage, typically `sig` for signatures |
| `alg` | Intended algorithm, if published |
| `key_ops` | Allowed operations, e.g. `verify` |

Illustrative example, not a usable production key:

```json
{
  "kty": "RSA",
  "kid": "issuer-signing-2026-11",
  "use": "sig",
  "alg": "PS256",
  "key_ops": ["verify"],
  "n": "<base64url-modulus>",
  "e": "AQAB"
}
```

Field `n` is a placeholder. `e = AQAB` represents the common public exponent 65537. A public JWK must never include private parameters such as `d`, `p`, `q`, `dp`, `dq`, or `qi`.

**JWKS (JSON Web Key Set)** is a collection of JWKs. Issuers typically publish JWKS at an HTTPS endpoint configured in the verification system. The verifier must bind the key set to the right issuer and trust policy. Never trust a URL supplied by an unauthenticated JWT merely because the URL looks valid.

### 7.3. Key Rotation

A planned rotation can proceed as follows:

1. Generate a new RSA key pair, verify key size, and store the private key securely.
2. Publish the new public key in JWKS so verifiers update before the issuer starts using it.
3. During the transition window, retain both old and new public keys; the issuer begins signing new tokens with the new private key and sets the corresponding `kid`.
4. Wait for tokens signed with the old key to expire, plus any allowed delay or clock skew under policy.
5. Remove the old public key from JWKS and verifiers, then handle the old private key per retention/destruction policy.

If a private key is compromised, this becomes incident response rather than routine rotation. You must cease trusting the compromised key, assess issued tokens, revoke affected sessions/tokens via appropriate mechanisms, and deploy a new key. Simply switching PS256 to PS512 does not resolve the incident.

### 7.4. Unauthenticated Headers and Key Sources

`kid` may be used to locate a public key in the trusted key set, but the header containing `kid` is unauthenticated until signature verification succeeds. Therefore:

- Look up `kid` in a managed key list; never use it directly as a file path or unsafe query.
- Bind keys to the issuer and permitted algorithms; the same `kid` can appear across different issuers.
- Do not automatically fetch `jku` or `x5u` from arbitrary URLs in a token; this can introduce SSRF risks or cause the verifier to trust an attacker's key.
- When fetching JWKS remotely, the endpoint must be trustedly configured, transport protected with TLS, and redirects, caching, and update errors properly controlled.

## 8. Implementation Mistakes and Security Risks

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Checking `alg` name without an allowlist | Tokens can choose algorithms outside policy | Configure an accepted algorithm allowlist on the verifier |
| Using arbitrary PSS parameters | MGF1 hash or salt length differing from JWA profile breaks compatibility; loose checks can create vulnerabilities | Use exact PS256/384/512 profiles supported by the JOSE library |
| Confusing PS256 with RS256 | Wrong padding scheme, verification failure, or wrong processing path | Bind each algorithm to the exact key type and scheme |
| Using an RSA public key as an HMAC secret | Can lead to algorithm confusion if the verifier mixes algorithm families | Segregate algorithms, key types, and configuration; never infer from token alone |
| Using a weak RNG to generate the salt | PSS randomness falls short of requirements, undermining security assumptions | Use a CSPRNG and standard cryptographic library |
| Writing EMSA-PSS manually | Easy to get MGF1, bit masks, salt, lengths, or trailer wrong | Never hand-roll cryptographic primitives in business code |
| Trusting a public key from a header URL | Attackers can control the key the verifier uses or trigger SSRF | Obtain keys solely from trustedly configured issuers/endpoints |
| Checking only the signature | Wrong-audience, expired, or wrong-type tokens are accepted | Validate claims and policies after verification |
| Assuming random salt stops replay | Bearer tokens can still be replayed | Enforce token lifetimes, audience, revocation, and suitable anti-replay measures |
| Assuming signature makes payload secret | Holders of the token can still read claims | Keep sensitive data out of JWS; use JWE if needed |

### 8.1. Algorithm Confusion

Suppose a verifier expects only PS256 with an RSA public key, yet also permits HS256 and uses the same raw bytes representing the public key as the HMAC secret. An attacker knowing the public key can compute an HMAC signature for a forged token. A misconfigured verifier might accept that token.

The defense is **binding algorithms to trusted configuration**, separating RSA key types from HMAC secrets, and accepting only algorithms designated for the issuer/token type. Never let the header's `alg` value alone dictate the entire verification mechanism.

### 8.2. Wrong Salt Length or MGF1

A general-purpose PSS library might expose options such as:

- MGF1 using SHA-1 or another hash function.
- Salt with a fixed length, equal to digest length, or auto-sized to message size.
- Custom trailer field values.

Those options do not mean a JWT verifier is allowed to accept any configuration. For instance, JWA's PS256 requires SHA-256, MGF1-SHA-256, and a 32-byte salt. If an issuer uses a 20-byte salt or MGF1-SHA-1, the signature is not standard-compliant PS256 and a JWA-compliant verifier must reject it.

## 9. When Should You Choose PS256, PS384, or PS512?

**Scenario A — Designing a new issuer where the entire system supports PSS.** You can choose PS256 as a pragmatic profile if it meets policy. Confirm that the signing library, verifiers, integrated services, and operational tools all support JWA's exact PSS parameters.

**Scenario B — Policy requires SHA-384 or SHA-512.** Choose PS384 or PS512 if components support them and key size is suitable. Signature length still depends on the RSA modulus and does not grow merely by changing the hash function.

**Scenario C — Integrating with legacy systems that only support PKCS#1 v1.5.** The RS family may be required for compatibility under an approved policy. Never edit `alg` inside an already-signed token's header; configure issuer and verifiers consistently.

**Scenario D — Ensuring verifiers cannot issue tokens.** RSA-PSS fits the model where the issuer retains the private key and APIs receive the public key to verify. Protect the public key source and restrict access to the private key.

**Scenario E — Needing smaller JWTs.** PS256, PS384, and PS512 have the same signature length when using the same RSA modulus. Reducing the SHA suffix does not make RSA signatures shorter; evaluate key size or another algorithm family against security and compatibility needs.

**Scenario F — Keeping claims confidential.** Moving from RS to PS or PS512 does not encrypt the payload. Minimize data placed in the token or use an appropriate encryption mechanism.

## 10. Common Misconceptions

**"PS512 produces a signature twice as long as PS256."** False when using the same RSA key pair. The suffix denotes the hash function; signature length depends on the RSA modulus.

**"Signing the same JWT always produces the same signature."** False with PSS. The random salt causes the signature to change across signing operations even with identical content and key.

**"The verifier needs to know the secret salt."** False. The salt is embedded within the signature structure and recovered during verification; it is not a secret key.

**"PS256 and RS256 can verify interchangeably because both are RSA/SHA-256."** False. PSS and PKCS#1 v1.5 are two distinct schemes with separate encoding structures and verification rules.

**"A valid signature means the token is valid across every API."** False. The verifier must still check issuer, audience, expiration, token type, and permissions.

**"PSS inherently prevents token replay."** False. The salt only participates in signature creation; a valid bearer JWT can still be replayed until expiration or revocation.

## 11. Self-Check Questions

1. What is the core difference between RSASSA-PSS and RSASSA-PKCS1-v1_5?
2. Why can signing the same message twice with PS256 produce two different signatures that are both valid?
3. According to JWA, which hash, MGF1, and salt length does PS256 use?
4. Why should a verifier not allow arbitrary salt-length configurations when verifying PS256?
5. If using the same 2,048-bit RSA key, do PS256 and PS512 have different signature lengths? Explain.
6. Why must you verify the verbatim `header64.payload64` instead of parsing and re-serializing JSON?
7. Should a token with a valid PS256 signature whose `aud` does not match the current API be accepted?
8. When a private key is compromised, what must be done besides generating a new key?

## 12. Standards and References

- [RFC 8017 — PKCS #1: RSA Cryptography Specifications Version 2.2](https://www.rfc-editor.org/rfc/rfc8017), especially sections on RSASSA-PSS and EMSA-PSS.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515), JWS Compact format and signing input.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518), especially **Section 3.5** defining PS256, PS384, PS512, and PSS parameters.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517), JWK/JWKS structure and key metadata.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519), JWT structure and registered claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725), recommendations on algorithms, key sources, verification, and distinguishing token types.
