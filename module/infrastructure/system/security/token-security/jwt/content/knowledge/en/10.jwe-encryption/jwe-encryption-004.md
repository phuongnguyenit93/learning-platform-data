# Authenticated Encryption and Integrity Verification of JWE

## 1. JWE Protects Content Using Authenticated Encryption

**JSON Web Encryption (JWE)** protects the payload with encryption and an integrity-checking mechanism. The recipient must verify that the encrypted data and the data included in the authenticated scope have not been altered before using the plaintext.

JWE uses content encryption algorithms defined in JOSE/JWA. Common choices include:

- **AEAD (Authenticated Encryption with Associated Data)** such as AES-GCM: encrypts the content while simultaneously producing an authentication tag to verify the ciphertext and auxiliary data.
- **AES-CBC combined with HMAC** such as `A128CBC-HS256`: encrypts using AES-CBC and produces a tag using HMAC according to the construction specified in JWA.

A Compact JWE typically has the form:

```text
BASE64URL(protected-header)
.BASE64URL(encrypted-key)
.BASE64URL(iv)
.BASE64URL(ciphertext)
.BASE64URL(authentication-tag)
```

Where:

- **Protected header** contains integrity-protected JOSE parameters, including the content encryption algorithm `enc`.
- **Encrypted key** carries the CEK protected per `alg`, or is empty for direct CEK use/derivation mechanisms.
- **IV/nonce** is the input parameter for the content encryption operation.
- **Ciphertext** is the encrypted content.
- **Authentication tag** is the value used to verify data integrity and authenticity per the algorithm.

Authenticated encryption has two related yet distinct goals:

1. **Confidentiality:** someone without the key cannot read the plaintext.
2. **Integrity/authentication:** the recipient detects unauthorized modifications to the ciphertext and authenticated associated data.

The word "authentication" in AEAD refers to authenticating data with a cryptographic key. It **does not by itself prove the identity of the JWT issuer**. This distinction is critical when designing a system.

This lesson belongs to the **JWE Encryption** section of the **Security - JSON Web Token (JWT)** (`SECURITY_TOKEN_SECURITY_JWT`) module. The principles below apply to JWT/JOSE standards generally, independent of Java, Spring Security, or a specific platform.

## 2. Authentication Tag and Additional Authenticated Data (AAD)

### 2.1. What is the authentication tag?

During encryption, the content algorithm generates ciphertext and an **authentication tag**. During decryption, the recipient uses the key and corresponding parameters to verify the tag.

If the tag is invalid, the data may have been modified, the key may be wrong, the IV/AAD may mismatch, or the token may be corrupted. The recipient must reject the JWE and must not pass unauthenticated plaintext to business processing.

A tag is not a digital signature. With AES-GCM, any party holding the CEK can generate valid ciphertext and tag. With a shared CEK, all parties holding that key are capable of creating data authenticated by that key.

### 2.2. What is AAD?

**AAD (Additional Authenticated Data)** is data included in the integrity authentication calculation that is **not encrypted**. Observers can read the AAD, but modifying the AAD will invalidate the tag.

In JWE Compact Serialization, the AAD is the ASCII string of the Base64url-encoded protected header:

```text
AAD = ASCII(BASE64URL(UTF8(JWE Protected Header)))
```

This means the protected header is bound to the authentication tag. Example header:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "recipient-key-01",
  "cty": "JWT"
}
```

The protected header remains **readable** from the token; Base64url is only a representation encoding. However, if someone alters the header content, the recomputed AAD string will differ and tag verification will fail.

In JWE JSON Serialization, the structure may also carry an `aad` field containing additional AAD. When this field is used, the AAD for content encryption is formed per RFC 7516 rules from the Base64url-encoded protected header and the Base64url-encoded additional AAD value, separated by a dot:

```text
AAD = ASCII(BASE64URL(UTF8(Protected Header)))
      || "."
      || BASE64URL(JWE AAD)
```

AAD is not confidential. Do not place passwords, private keys, or claims meant to be hidden into AAD or headers.

### 2.3. Which data is protected?

With AEAD content encryption, the tag binds the ciphertext, IV/nonce, and AAD per the algorithm specification. With AES-CBC-HMAC in JWA, HMAC is computed over AAD, IV, ciphertext, and a field representing the AAD length.

| Component | Is Encrypted? | Integrity-Checked by Content Mechanism? |
| --- | --- | --- |
| Plaintext | Yes, becomes ciphertext | Yes, via ciphertext authentication |
| Ciphertext | Already encrypted data | Yes |
| IV/nonce | No | Yes |
| Protected header / AAD | No | Yes |
| Authentication tag | No; transmitted with token | Verified by recipient |
| Unprotected headers in JSON Serialization | No | Not directly protected by the tag |
| Encrypted key | Protected per `alg` mechanism | Not part of content AAD; handled per key management algorithm |

This table should not be interpreted to mean that every JWE component is authenticated in the exact same way. Content encryption authenticates AAD and content data per `enc`; protecting and recovering the CEK is the responsibility of `alg`. Modifying the encrypted key typically causes CEK recovery to fail or yields a mismatched CEK that fails tag verification, but the raw encrypted key is not part of the content encryption AAD.

## 3. AES-GCM: AEAD Authenticated Encryption

**AES-GCM** combines AES with Galois/Counter Mode to provide encryption and authentication in a single operation.

Common AES-GCM content algorithms in JWE:

| Algorithm | CEK Length | IV/nonce | Authentication Tag |
| --- | ---: | ---: | ---: |
| `A128GCM` | 128 bits (16 bytes) | 96 bits (12 bytes) | 128 bits (16 bytes) |
| `A192GCM` | 192 bits (24 bytes) | 96 bits (12 bytes) | 128 bits (16 bytes) |
| `A256GCM` | 256 bits (32 bytes) | 96 bits (12 bytes) | 128 bits (16 bytes) |

### 3.1. Encryption and decryption flow

```mermaid
flowchart TD
    P[Plaintext] --> E[AES-GCM encrypt]
    K[CEK] --> E
    N[IV / nonce] --> E
    A[Protected header / AAD] --> E
    E --> C[Ciphertext]
    E --> T[Authentication tag]
    C --> J[Assemble JWE]
    T --> J
    N --> J
    A --> J
    J --> D[AES-GCM decrypt and verify]
    K2[CEK] --> D
    D -->|Valid tag| O[Plaintext accepted]
    D -->|Invalid tag| X[Reject JWE]
```

On the receiving side, the algorithm not only decrypts the ciphertext but also verifies the tag using the CEK, IV, and AAD. Only when verification succeeds is the plaintext result considered valid.

### 3.2. IV/nonce must be unique with the same CEK

With AES-GCM, **never reuse the same IV/nonce with the same CEK**. Nonce repetition can severely compromise confidentiality and integrity, potentially allowing inference of plaintext information or creation of forged data.

Rules:

- Use a JOSE library or a verified nonce generation mechanism.
- Standard JWE configurations normally use a 96-bit IV; do not arbitrarily change the IV size if the algorithm does not permit it.
- If using `dir` or a long-lived CEK, ensure nonces never collide across all encryptions using the same key, even when multiple servers issue tokens concurrently.
- Do not use timestamps, easily reset local counters, or predictable values as nonces if the design cannot prove uniqueness.
- When uniqueness cannot be guaranteed, redesign the key lifecycle or nonce generation strategy according to appropriate cryptographic guidance.

If each JWE has its own random CEK, the probability of nonce collision across different CEKs does not cause the same violation as reusing a nonce with the same CEK. Even so, you must still use a proper library and compliant IV generation process.

### 3.3. A wrong tag must fail decryption

Some libraries expose APIs that output plaintext bytes into a buffer during decryption and only verify the tag at the end. The application must ensure that this plaintext is never used, forwarded, logged, or parsed before authentication completes.

Never ignore a tag error, substitute a default tag, or proceed with plaintext that "looks valid." An invalid tag means the JWE must be rejected.

## 4. AES-CBC-HMAC: Encryption and Authentication per JWA Construction

JWA also defines content algorithms combining **AES-CBC** and **HMAC-SHA-2**. Examples:

- `A128CBC-HS256`
- `A192CBC-HS384`
- `A256CBC-HS512`

Unlike AES-GCM, this model uses a CEK composed of two halves:

- The first half is **MAC_KEY**, used to compute HMAC.
- The second half is **ENC_KEY**, used to encrypt with AES-CBC.

| Algorithm | Total CEK Length | MAC_KEY | ENC_KEY | Tag Length |
| --- | ---: | ---: | ---: | ---: |
| `A128CBC-HS256` | 256 bits | 128 bits | 128 bits | 128 bits |
| `A192CBC-HS384` | 384 bits | 192 bits | 192 bits | 192 bits |
| `A256CBC-HS512` | 512 bits | 256 bits | 256 bits | 256 bits |

### 4.1. How the tag is computed per JWA

For AES-CBC-HMAC-SHA2 algorithms, the general process is:

1. Split the CEK into `MAC_KEY` and `ENC_KEY` in the order specified by JWA.
2. Encrypt the plaintext with AES-CBC using `ENC_KEY`, a 128-bit IV, and standard padding.
3. Construct AAD from the protected header (and additional AAD if used by JWE JSON Serialization).
4. Create `AL`, the 64-bit big-endian representation of the AAD length in bits.
5. Compute HMAC over the concatenation `AAD || IV || ciphertext || AL`.
6. Take the leftmost bits corresponding to the tag length defined for the algorithm.

```text
MAC_INPUT = AAD || IV || CIPHERTEXT || AL
HMAC_VALUE = HMAC(SHA-2, MAC_KEY, MAC_INPUT)
AUTH_TAG = LEFTMOST_REQUIRED_BITS(HMAC_VALUE)
```

Upon decryption, the recipient must recompute the tag and perform a secure comparison before accepting the plaintext. A standard-compliant JOSE implementation must be used; do not manually combine AES-CBC and HMAC in an arbitrary order.

### 4.2. Why must authentication happen before using plaintext?

AES-CBC on its own provides only encryption, not data authentication. If an application performs CBC decryption before checking the MAC or exposes differences between padding errors and MAC errors, an attacker can exploit a **padding oracle** or error side-channels to infer plaintext.

With JWE AES-CBC-HMAC algorithms, the authentication flow defined by the standard must be followed. Implementations should verify the MAC before CBC decryption and must not reveal cryptographic error details to the sender. Good JOSE libraries encapsulate this workflow.

## 5. Comparing AES-GCM and AES-CBC-HMAC

| Criterion | AES-GCM | AES-CBC-HMAC |
| --- | --- | --- |
| Model | AEAD, encryption and authentication in the same algorithm | Combines AES-CBC with HMAC per JWA |
| CEK | Single key matching AES key length | CEK split into MAC_KEY and ENC_KEY |
| IV | 96 bits in JWE GCM algorithms | 128 bits |
| Tag | 128 bits | 128, 192, or 256 bits depending on algorithm |
| Prominent operational risk | Never reuse nonce with the same CEK | Authentication/decryption order, padding oracle, and MAC handling |
| Implementation approach | Use AEAD API with tag authentication | Use exact JWA construction, never roll your own |

AES-GCM is generally the simpler choice when both sides support it and can manage nonces properly. AES-CBC-HMAC remains a standard algorithm suite but requires exact implementation of both encryption and MAC parts.

Do not choose an algorithm solely because of tag length or a larger bit count in the name. Consider cryptographic policy, interoperability, libraries, and key management model.

## 6. Protected Header and Unprotected Header

JWE JSON Serialization can express multiple header areas:

- **Protected Header:** Base64url-encoded and included in AAD.
- **Shared Unprotected Header:** shared header not included in AAD.
- **Per-Recipient Unprotected Header:** per-recipient header info, not included in AAD.

JWE Compact Serialization only has a protected header.

The protected header is authenticated by the tag, yet not encrypted. Conversely, unprotected headers in JSON Serialization can be modified without causing the content tag to fail. Therefore:

- Do not rely on unprotected header values to decide permissions, issuer, token type, or security policy.
- Follow the header placement specified by RFC 7516/JWA for each parameter.
- Restrict `alg` and `enc` algorithms via trusted application configuration; do not let the token expand the list of accepted algorithms.
- `kid` is only a key selection hint. Map `kid` to a trusted keystore; never load arbitrary keys from a source specified by the token.
- Headers and metadata requiring authentication must reside in the integrity-protected area per JOSE rules.

For example, if `cty` indicates that the plaintext is a nested JWT, the recipient must rely on the protected header and configured format policy. Do not use an unauthenticated `cty` value as the basis for routing a token to a different processor.

## 7. What Happens When a JWE Is Modified?

Suppose a JWE uses `A256GCM`. The following scenarios normally cause authentication verification to fail:

| Attacker Action | Expected Outcome |
| --- | --- |
| Modify ciphertext | Tag becomes invalid |
| Modify IV/nonce | Tag becomes invalid |
| Modify protected header, e.g. `enc` or `cty` | AAD changes; tag becomes invalid |
| Modify additional AAD in JSON Serialization | AAD changes; tag becomes invalid |
| Modify authentication tag | Tag check fails |
| Replace encrypted key | CEK recovery may fail or yield mismatched CEK; content authentication fails |
| Modify unprotected header | Content tag does not necessarily detect it; application must not trust that value as authenticated metadata |

This is why **protected** and **unprotected** must be distinguished. Not every byte appearing in a JSON JWE is automatically protected by the tag.

When a tag is invalid, the external response should be a generic JWE validation error, without disclosing details such as whether the failure was due to padding, tag, key, or internal structure. Internal logs may record sanitized technical error codes, but must not log plaintext, CEK, or secret keys.

## 8. JWE Integrity Does Not Mean Issuer Identity Authentication

A common misconception is: "JWE has an authentication tag, so the JWT issuer has already been verified." This is **incorrect**.

The authentication tag proves that the content matches the key and parameters used to generate the tag. It does not create digital signature proof tied to a specific issuer:

- With `dir` or a symmetric key, any party holding the CEK can generate a JWE with a valid tag.
- With encryption to a recipient's public key, anyone possessing that public key can create a JWE addressed to the recipient.
- A valid JWE therefore does not automatically prove that the claims were issued by a trusted issuer.

If the system needs both content confidentiality and issuer origin authentication, a common pattern is a **nested JWT: sign a JWS first, then encrypt the JWS with JWE**.

```mermaid
flowchart TD
    A[JWT Claims] --> B[Sign with issuer key]
    B --> C[JWS]
    C --> D[Authenticated encryption with JWE]
    D --> E[Recipient receives JWE]
    E --> F[Decrypt and verify JWE tag]
    F --> G[Extract inner JWS]
    G --> H[Verify JWS signature]
    H --> I[Check issuer, audience, expiration, and permissions]
```

Example outer protected header:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "cty": "JWT"
}
```

`cty: "JWT"` indicates that the JWE plaintext is a nested JWT inside. The recipient decrypts the JWE, verifies the JWS signature using a trusted issuer key, and only then checks claims and permissions. Do not skip JWS verification just because the JWE tag is valid.

## 9. Integrity Also Does Not Prevent Token Replay

A valid JWE can be copied verbatim and resent. The authentication tag detects data tampering, yet has no knowledge of whether a token has been used before.

To mitigate replay risk, depending on flow type and business requirements, combine:

- Short lifetime via `exp` and validation of `nbf` when used.
- Token identifier such as `jti` with stateful storage to detect or reject reuse.
- Nonce or challenge bound to a specific transaction.
- Sender-constraining the token or binding it to an authenticated channel where supported by the protocol.
- Session/token revocation and access restriction when token compromise is detected.

Do not confuse the AES-GCM IV with an application-level anti-replay nonce. The IV serves the cryptographic security of the encryption operation; it does not by itself guarantee a token is accepted only once.

## 10. Pseudocode Example of Safe JWE Handling

The code below illustrates how to use a JOSE library. Function names are conceptual and do not represent the API of a specific language.

```text
// RECIPIENT
try {
    // Library handles obtaining CEK, verifying tag, and decrypting.
    // Returns plaintext only when authentication succeeds.
    plaintext = JOSE.decryptAndAuthenticate(
        jwe = receivedToken,
        recipientKey = trustedRecipientKey,
        allowedKeyManagementAlgorithms = ["RSA-OAEP-256"],
        allowedContentEncryptionAlgorithms = ["A256GCM"]
    )
} catch (InvalidJWE | AuthenticationFailed) {
    rejectRequestWithGenericAuthenticationError()
    stop
}

// If plaintext is a nested JWT:
innerJws = parseJWT(plaintext)
claims = JOSE.verifyJWS(
    token = innerJws,
    trustedIssuerKeys = configuredIssuerKeys,
    allowedAlgorithms = ["ES256"]
)

// Validate semantics and authorization after verifying signature.
validateIssuerAudienceExpiryNotBeforeAndAuthorization(claims)
```

Principles to uphold:

1. Use a maintained JOSE library with proper algorithm support.
2. Configure the allowed `alg` and `enc` lists from the application side.
3. Only use plaintext after the library successfully verifies the tag.
4. If there is a nested JWS, verify its signature with a trusted issuer key.
5. Finally validate issuer, audience, expiration, token type, and permissions.
6. Never write full tokens, plaintext, CEKs, or private keys to logs.

## 11. JWE Integrity Verification Checklist

- [ ] Selected content algorithms that are supported and explicitly permitted.
- [ ] Recipient verifies the authentication tag before using plaintext.
- [ ] With AES-GCM, IV/nonce is never reused with the same CEK.
- [ ] Protected header and AAD are processed accurately according to the JWE Serialization in use.
- [ ] Unprotected headers are never used as evidence of issuer, permissions, or security policy.
- [ ] Encrypted key is handled properly per `alg`; JWE components are never manually modified.
- [ ] Tag, key, or structural errors result in token rejection; there is no fallback bypassing authentication.
- [ ] With AES-CBC-HMAC, MAC is verified per JWA and padding oracles are prevented.
- [ ] If issuer authentication is required, JWS signature or an equivalent origin-authentication mechanism is checked.
- [ ] Separate controls exist for replay, revocation, and token expiration.
- [ ] Logs and error responses do not leak plaintext or details that could aid attacks.

**Conclusion:** JWE uses authenticated encryption to protect confidentiality and detect modifications to ciphertext and AAD. The recipient may only use plaintext after the tag validates. The protected header is authenticated yet still readable; unprotected headers are not protected by the tag. The authentication tag neither replaces an issuer-authenticating signature nor prevents token replay. A secure design combines JWE authentication, origin verification when needed, claim validation, and proper session management.

### Standard References

- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
