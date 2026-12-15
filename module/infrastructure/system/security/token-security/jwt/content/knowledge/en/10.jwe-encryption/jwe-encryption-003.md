# Content Encryption Key and Mechanisms to Protect It

## 1. The CEK Is at the Core of a JWE

In JSON Web Encryption (JWE), the **CEK (Content Encryption Key)** is the key used by the content encryption algorithm `enc` to transform plaintext into ciphertext and produce integrity authentication data. The CEK is the key material that directly protects the JWT content or data placed inside the JWE.

A JWE typically involves two layers of cryptographic work:

- **Key protection:** enabling the authorized recipient to obtain the CEK. This is governed by the `alg` parameter.
- **Content protection:** using the CEK to encrypt and authenticate the plaintext. This is governed by the `enc` parameter.

The CEK is not sent in raw form inside a JWE. With wrapping or public-key encryption key management algorithms, the JWE carries a protected form of the CEK in the `encrypted_key` component. With certain direct mechanisms, this component is empty because both parties already possess or can derive the CEK by other means.

This lesson belongs to the **JWE Encryption** section of the **Security - JSON Web Token (JWT)** (`SECURITY_TOKEN_SECURITY_JWT`) module. The content focuses on the CEK lifecycle and key protection methods in the JOSE standard in general, independent of programming language or framework.

## 2. Lifecycle of the CEK

A typical JWE flow with a wrapping-style key management algorithm can be described as follows:

```mermaid
flowchart TD
    A[Select enc algorithm] --> B[Determine CEK length]
    B --> C[Generate random CEK using CSPRNG]
    C --> D[Select alg and recipient key]
    D --> E[Protect CEK: encrypt or wrap]
    C --> F[Encrypt plaintext using CEK and enc]
    E --> G[encrypted_key]
    F --> H[Ciphertext, IV, and authentication tag]
    G --> I[Assemble JWE]
    H --> I
    I --> J[Recipient obtains CEK via alg]
    J --> K[Authenticate and decrypt content via enc]
    K --> L[Use plaintext only after authentication succeeds]
```

The exact sequence depends on `alg`. With `dir` or direct `ECDH-ES`, the CEK is not necessarily generated first and then wrapped: the shared key or derived key can itself be the CEK.

### Steps to Understand Clearly

1. **Choose `enc` before generating the CEK.** The CEK length and structure depend on the content encryption algorithm.
2. **Generate a sufficiently strong CEK.** For mechanisms using a random CEK, the key must be generated from a cryptographically secure pseudorandom number generator (CSPRNG), never from timestamps, standard UUIDs, application-level random numbers, or predictable values.
3. **Protect the CEK according to `alg`.** The CEK can be encrypted with the recipient's public key, wrapped with a symmetric KEK, or derived via ECDH. A shared key can also be used directly via `dir`.
4. **Encrypt the content according to `enc`.** Use the CEK together with the IV/nonce and parameters required by the algorithm.
5. **Package the JWE.** Place the protected header, encrypted key, IV, ciphertext, and authentication tag into the appropriate JWE structure.
6. **Decrypt at the recipient.** Obtain the CEK via `alg`, then authenticate and decrypt the content via `enc`. Pass plaintext to business logic only after authentication succeeds.
7. **Manage the CEK after use.** Minimize its lifetime in memory, do not log it, do not store plaintext longer than necessary, and securely clean up when the task finishes.

In a design using key wrapping, **each JWE typically has its own random CEK**. Thus, exposure of one CEK limits impact to the message encrypted with that CEK. Reusing one CEK across many messages increases the blast radius if the key is compromised and creates additional IV/nonce control requirements.

## 3. CEK Length and Structure Depend on `enc`

You cannot pick an arbitrary CEK length. The `enc` algorithm specifies the exact key size and interpretation.

| `enc` Algorithm | CEK Length | Notes |
| --- | ---: | --- |
| `A128GCM` | 128 bits (16 bytes) | AES-GCM with 128-bit AES key |
| `A192GCM` | 192 bits (24 bytes) | AES-GCM with 192-bit AES key |
| `A256GCM` | 256 bits (32 bytes) | AES-GCM with 256-bit AES key |
| `A128CBC-HS256` | 256 bits (32 bytes) | Split into 128-bit MAC key and 128-bit AES-CBC key |
| `A192CBC-HS384` | 384 bits (48 bytes) | Split into 192-bit MAC key and 192-bit AES-CBC key |
| `A256CBC-HS512` | 512 bits (64 bytes) | Split into 256-bit MAC key and 256-bit AES-CBC key |

For CBC-HMAC algorithms, the CEK is a concatenated key string as specified by JWA: the first half is for MAC, and the second half is for AES-CBC encryption. Do not use the entire CEK as a single AES key or reverse the order of the halves.

For example:

- `A256GCM` requires a 32-byte CEK.
- `A128CBC-HS256` also requires a 32-byte total CEK, but the split into MAC key and AES key is completely different.
- Two algorithms having the same total CEK byte count does not mean keys can be used interchangeably. Each CEK must be generated and used strictly for the designated algorithm.

Algorithm names containing numbers do not always indicate the same parameter. Rely on the JWA specification to determine CEK length, subkeys, IV, and tag.

## 4. Ways for the Recipient to Obtain the CEK

### 4.1. Encrypting the CEK with the recipient's public key

With algorithms such as `RSA-OAEP-256`:

1. The issuer generates a random CEK per the requirements of `enc`.
2. The issuer uses the recipient's **public key** to encrypt the CEK.
3. The result is placed in `encrypted_key`.
4. The recipient uses the corresponding **private key** to recover the CEK.
5. The recipient uses the CEK to authenticate and decrypt the content.

```mermaid
flowchart LR
    C[Random CEK] --> E[Encrypt CEK with public key]
    E --> EK[encrypted_key]
    EK --> D[Decrypt with private key]
    D --> C2[CEK at recipient]
    C2 --> P[Decrypt JWE content]
```

The advantage is that the sender only needs the public key and does not need to hold the recipient's private decryption key. However, **anyone with the public key can create an encrypted JWE addressed to the recipient**. Successful decryption therefore does not prove that the token was issued by a specific issuer. If origin authentication is required, a JWS signature or an appropriate origin authentication mechanism must be verified.

### 4.2. Wrapping the CEK with a symmetric key (KEK)

A **KEK (Key Encryption Key)** is a key used to protect another key. In JWE, algorithms such as `A128KW`, `A192KW`, and `A256KW` use AES Key Wrap to wrap the CEK.

Process:

1. Both parties already have a KEK distributed over a trusted channel.
2. The issuer generates a random CEK.
3. The issuer uses the KEK to wrap the CEK into the encrypted key.
4. The recipient uses the same KEK to unwrap and recover the CEK.
5. The CEK is used for `enc`.

```text
Random CEK
     |
     | AES Key Wrap with KEK
     v
encrypted_key
     |
     | AES Key Unwrap with same KEK
     v
Recovered CEK
```

KEK and CEK have distinct roles:

| Property | CEK | KEK |
| --- | --- | --- |
| Role | Encrypts JWE content | Protects the CEK |
| Used by | `enc` | Key management algorithm `alg` |
| Recommended scope | Typically scoped per JWE when using wrapping | May protect multiple CEKs within a managed scope |
| If compromised | Can decrypt content using that CEK | Can unwrap CEKs protected by that KEK |
| Needs protection | Yes, especially in memory and logs | Yes, typically needs storage in KMS/HSM or controlled secret store |

Do not confuse **AES Key Wrap** with AES-GCM used for content encryption. Key Wrap only protects the CEK; `enc` still performs the payload encryption.

### 4.3. ECDH key agreement to derive a CEK or KEK

With `ECDH-ES`, the two parties use Elliptic Curve Diffie-Hellman combined with a specified KDF to derive shared key material.

There are two forms:

- **Direct `ECDH-ES`:** The KDF produces the CEK used directly for `enc`. There is no separate encrypted key.
- **`ECDH-ES+A256KW`** (or other AES Key Wrap variants): ECDH/KDF produces a KEK, and then the KEK wraps a separate random CEK. In this case, the encrypted key is non-empty.

The sender's ephemeral public key information may be represented by the `epk` parameter in the JOSE Header. The ECDH private key is never placed in the token.

Do not arbitrarily use raw ECDH output as an AES key. The process must use the KDF and contextual information per JWA, including required parameters such as AlgorithmID and sender/recipient info when used.

**Note on forward secrecy:** `ECDH-ES` in JWE with a recipient's long-term public key does not automatically provide forward secrecy. If an attacker stores old tokens and later obtains the recipient's long-term private key, they may be able to derive the session keys for the stored tokens. Using ECDH-ES should not be treated as a guarantee that historical data cannot be decrypted after the recipient's key is compromised.

### 4.4. Directly using a shared key with `dir`

With `alg = dir`, the symmetric key already shared between both parties is used directly as the CEK. There is no CEK wrapping step, and the `encrypted_key` component is empty.

For example, `dir` combined with `A256GCM` requires a 256-bit symmetric key used as the CEK. Both parties must protect that same key.

This is a simple model, but it carries important operational consequences:

- Any party holding the key can decrypt the content.
- If the key is exposed, every JWE still decryptable with that key is at risk.
- When using AES-GCM, the IV/nonce must be unique for the same CEK. If a long-lived `dir` key is used for many tokens, the system must enforce this uniqueness across all encryptions using that key.
- Key rotation may require synchronized updates across sending and receiving parties.

`dir` is suitable when the key-sharing model is tightly managed and has clear key generation, distribution, and replacement mechanisms. It should not be chosen merely because the configuration has fewer steps.

### 4.5. Deriving a KEK from a password

Algorithms in the `PBES2` family use password-based key derivation to derive a KEK, then use the KEK to wrap the CEK. In JWE, the header contains parameters such as `p2s` (salt input) and `p2c` (iteration count).

Human passwords typically have lower entropy than random keys. Therefore, if using this method:

- The password must have adequate strength and must not be placed in the token.
- Validate the KDF policy, salt, and iteration count according to algorithm requirements and system capacity.
- Avoid reusing one shared password across many recipients or multiple environments.
- Account for offline password-guessing risks if an attacker obtains the JWE.

PBES2 does not turn a weak password into a strong secret. If the system can use random keys managed via KMS/HSM, that is usually a better operational choice.

## 5. Choosing a CEK Protection Model by Architecture

| Model | When to Consider | Points to Manage |
| --- | --- | --- |
| RSA-OAEP | Sender encrypts for a recipient with a public/private key pair | Protecting private key, key version IDs, revocation and rotation |
| AES Key Wrap | Parties already have a securely distributed symmetric KEK | KEK distribution, restricting unwrap permissions, rotation |
| Direct ECDH-ES | Want to derive the CEK from standard key agreement | Managing ECDH keys, curves, KDF, and header parameters |
| ECDH-ES + AES Key Wrap | Want to derive a KEK and then separately protect the CEK | Both ECDH key management and KEK lifecycle |
| dir | Two-party shared symmetric key model with strict controls | Sharing scope, nonce uniqueness, rotation, and number of key holders |
| PBES2 | Password-based integration cases with a clear justification | Password strength, salt, KDF cost, and offline brute-force resistance |

No single model fits every system. Start from the number of recipients, trust boundaries, key distribution method, rotation requirements, and impact if a key is compromised.

## 6. One CEK for Multiple Recipients

JWE JSON Serialization supports representing a single encrypted payload for multiple recipients. A common pattern is:

1. The issuer generates **one CEK** to encrypt the plaintext once.
2. For each recipient, the issuer protects that same CEK using the corresponding key or key management mechanism.
3. Each recipient has its own key management entry, including an encrypted key when required by the algorithm.
4. Each recipient uses its own key to recover the same CEK and decrypt the same ciphertext.

```mermaid
flowchart TD
    P[Plaintext] --> E[Encrypt once using CEK]
    C[CEK] --> E
    C --> R1[Protect CEK for recipient A]
    C --> R2[Protect CEK for recipient B]
    R1 --> K1[Encrypted key A]
    R2 --> K2[Encrypted key B]
    E --> CT[Shared ciphertext and tag]
    K1 --> J[JWE JSON Serialization]
    K2 --> J
    CT --> J
```

This means every successfully configured recipient can read **the exact same content**. If different parties have different data access permissions, create separate JWEs for each permission group or design the payload accordingly; do not use a multi-recipient JWE to simulate per-claim authorization.

Direct methods such as `dir` and direct `ECDH-ES` have recipient-count limitations: they create or use a CEK directly for one recipient, so the same ciphertext cannot be arbitrarily reused for multiple recipients with different CEKs. When multiple recipients are needed, use an appropriate key wrapping model or create separate JWEs.

## 7. Managing CEK and KEK with KMS/HSM

In production systems, sensitive keys should not sit in source code, public configuration files, uncontrolled environment variables, or log stores. A **KMS (Key Management Service)** or **HSM (Hardware Security Module)** can be used to protect long-term keys.

Common deployment models:

- **KMS holds the KEK:** the application asks the KMS to wrap/unwrap the CEK using the KEK. The application only holds the plaintext CEK for the duration needed to call the JOSE library to encrypt the content.
- **HSM holds the private key:** decrypting the encrypted key with the private key takes place inside the HSM, limiting export of the private key outside.
- **KMS generates a data key:** some KMS APIs generate a data key and return both the plaintext key and a KMS-protected version. The plaintext key serves as a short-lived CEK; the KMS-protected version supports storage or recovery per the provider's mechanism.

Distinguish **a cloud provider's envelope encryption** from the **standard JWE format**. An encrypted key blob returned by a KMS is not automatically a valid JWE `encrypted_key` component. To produce an interoperable JWE, you must use the `alg` algorithms and representations defined by JOSE/JWA; do not invent custom algorithm names or stuff arbitrary data into standard fields.

### Operational Principles with KMS/HSM

1. **Least privilege:** only services that need to create or decrypt JWEs have permission to invoke the corresponding operations.
2. **Environment separation:** development, staging, and production keys must be isolated.
3. **Purpose separation:** do not use the same key for JWS signing, CEK management, and content encryption unless the design explicitly permits it.
4. **Auditing:** record who requested wrap/unwrap, timestamp, and key version; never log plaintext keys, CEKs, or sensitive plaintext.
5. **Access restriction:** restrict network access, workload identity, administrative privileges, and key export permissions.
6. **Recoverability:** establish key backup or recovery procedures appropriate to the key type and policy; test recovery before an incident occurs.
7. **Monitoring:** alert on unusual decryption volumes, out-of-region access, authentication failures, and usage of retired key versions.

## 8. Key Rotation, Revocation, and Compromise Response

Keys without a clear lifecycle management plan become long-term weaknesses. A policy should define at least the following states: newly created, active, decrypt-only, expired/issuance-stopped, revoked, and compromised.

### 8.1. Planned Rotation

A key rotation process typically includes:

1. Create a new key version and register the new key in the recipient's trust store.
2. Update the issuer to use the new key for new JWEs.
3. Keep the old key in **decrypt-only** mode while old tokens remain valid or still require processing.
4. Monitor the volume of tokens still using the old key version.
5. Once the transition window ends and old data no longer needs decryption, disable or destroy the old key according to retention policy.

`kid` can help select a key version, but `kid` is only an identifier. The key resolver must map it into a preconfigured trusted key store; never treat an untrusted `kid` value as grounds to fetch arbitrary keys from an external URL or system.

### 8.2. Can the KEK Be Rotated Without Re-Encrypting the Entire Payload?

In the key wrapping model, the CEK protects the payload while the KEK protects the CEK. Therefore, in principle it is possible to:

1. Use the old KEK to unwrap the CEK.
2. Use the new KEK to re-wrap the same CEK.
3. Update the key management part of the JWE.

This can avoid re-encrypting large payloads. However, you must not modify the JWE string using simple text replacement. The protected header participates in content authentication (AAD); if the header or protected key information changes, the tag must be recomputed per standard. Use a JOSE library that supports the corresponding rewrap workflow and test compatibility.

In JWE Compact, `kid` typically sits in the protected header; changing it alters the AAD, so you cannot simply swap the encrypted key and keep the same tag. In JSON Serialization, header placement and per-recipient entries must also follow JOSE protection rules. Without safe rewrap tooling and procedures, the more controllable option is to issue a new JWE.

### 8.3. When a Key Is Compromised

If a decryption key or KEK is suspected of being exposed:

- Stop using that key to encrypt new JWEs.
- Assess which tokens and data were protected by the affected key.
- Revoke or disable the key version as supported by the system.
- Rotate keys, update senders/recipients, and restrict acceptance of old tokens.
- If bearer tokens may have been stolen, revoke sessions/tokens or apply appropriate anti-replay measures; rotating the encryption key alone does not necessarily invalidate already-issued tokens.
- Inspect KMS/HSM access logs, key usage timestamps, and records where CEK or plaintext might have been exposed.
- Evaluate whether stored data must be re-encrypted and notify affected parties per organizational procedure.

**Key revocation and token revocation are two different things.** An already-decrypted token or an access token still accepted by an API can remain valid even after the system rotates the key used to create new JWEs.

## 9. Common Key Protection Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Generating CEK from an insecure random source | Attacker may guess or reconstruct the key | Use a CSPRNG or trusted JOSE/KMS library |
| Using a CEK of the wrong length for `enc` | Decryption errors or invalid configuration | Let the library enforce length per JWA |
| Using KEK directly to encrypt payload when design requires a separate CEK | Confused key roles, non-compliant algorithm usage | Clearly distinguish CEK and KEK |
| Reusing an IV with the same AES-GCM CEK | Can leak information and break authentication | Guarantee IV uniqueness per AES-GCM requirements |
| Using one key for multiple cryptographic purposes | Increases cross-protocol risk and compromise blast radius | Separate keys by purpose, algorithm, and environment |
| Logging plaintext CEK/KEK or sending to telemetry | Log readers can decrypt tokens | Redact sensitive data, restrict logs and access |
| Distributing KEK to too many services | Broadens the scope capable of unwrapping CEKs | Least privilege and per-service key partitioning |
| Not keeping old key versions during transition | Old tokens fail to decrypt | Rotation plan and compatibility window |
| Keeping old keys indefinitely | Compromised keys can still decrypt historical data | Key retention, revocation, and destruction policies |
| Believing JWE has authenticated the issuer | May accept tokens from unwanted sources | Verify JWS or appropriate origin authentication mechanism |
| Believing ECDH-ES inherently provides forward secrecy | Underestimates long-term key compromise risk | Evaluate key model and actual token retention periods |

## 10. Example Flow for Issuing and Receiving JWE

The following pseudocode illustrates how to use a JOSE library. Function names are illustrative only, not the API of a specific language or provider.

```text
// ISSUER
claims = {
    "iss": "https://issuer.example",
    "sub": "user-42",
    "aud": "billing-api",
    "exp": unixNow() + 300
}

// Library generates CEK per A256GCM requirements,
// uses recipient's public key to protect the CEK.
jwe = JOSE.encrypt(
    plaintext = serialize(claims),
    recipientPublicKey = billingEncryptionPublicKey,
    alg = "RSA-OAEP-256",
    enc = "A256GCM",
    kid = "billing-key-v4"
)

// RECIPIENT
// Select private key from trusted keystore per configured policy.
plaintext = JOSE.decryptAndAuthenticate(
    jwe = jwe,
    recipientPrivateKey = billingEncryptionPrivateKey,
    allowedAlgs = ["RSA-OAEP-256"],
    allowedEncs = ["A256GCM"]
)

// Use plaintext only after JWE authentication succeeds.
claims = parse(plaintext)
validateIssuerAudienceExpiryAndAuthorization(claims)
```

In this example, the library generates the CEK, protects the CEK with RSA-OAEP-256, encrypts the content with AES-256-GCM, and verifies the tag upon decryption. The application does not need to build key operations manually.

If issuer authentication is required, the example above must still add a JWS signature verification step or equivalent mechanism. JWE protects content confidentiality and integrity; it does not by itself prove who issued the claims.

## 11. Key Lifecycle Design Checklist

- [ ] Determined the `enc` algorithm and exact CEK length.
- [ ] CEK is generated with a CSPRNG or derived via a properly configured standard mechanism.
- [ ] Clearly identified whether `alg` protects the CEK via public key, KEK, ECDH, direct key, or password-based KDF.
- [ ] CEK and KEK roles, purposes, and usage scopes are separated and restricted.
- [ ] Long-term keys are stored in a KMS/HSM or properly controlled secret store.
- [ ] CEK, KEK, private keys, or sensitive plaintext are never written to logs.
- [ ] IV/nonce is generated and managed properly per algorithm; specifically never reuse an AES-GCM IV with the same CEK.
- [ ] Recipient only uses keys and algorithms in the configured trusted allowlist.
- [ ] `kid` is mapped to a trusted key store and never treated as proof of key authenticity.
- [ ] Rotation procedure, compatibility window for old tokens, revocation, and incident response are established.
- [ ] Evaluated the impact if a CEK, KEK, or long-term private key is compromised.
- [ ] If using multiple recipients, understood that every successful recipient can read the same payload.
- [ ] Separately verified the issuing source if business requirements mandate signatures or issuer authentication.

**Conclusion:** The CEK is the key directly protecting JWE content; `alg` dictates how the recipient obtains the CEK. A secure design must control how the CEK is generated, how it is protected, recipient scope, long-term key lifecycle, and key compromise response. Using the right cryptographic algorithm is only one part; access control, rotation, storage, and origin authentication also determine actual security.

### Standard References

- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
