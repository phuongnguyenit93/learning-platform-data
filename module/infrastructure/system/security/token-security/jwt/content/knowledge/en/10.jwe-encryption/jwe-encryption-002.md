# Distinguishing Key Management `alg` from Content Encryption `enc` in JWE

## 1. Two Parameters Answering Two Different Questions

In the **JSON Web Encryption (JWE)** standard of the **JSON Web Token (JWT)** ecosystem, the two parameters `alg` and `enc` frequently appear side by side in the JOSE Header, yet **they do not perform the same function**:

- **`alg` — Key Management Algorithm:** How do the issuer and recipient establish, generate, agree upon, or protect the **content encryption key**?
- **`enc` — Content Encryption Algorithm:** Which algorithm **encrypts and verifies the integrity of** the actual token content?

The content encryption key is called the **CEK (Content Encryption Key)**. This is the concept connecting the two parameters: `alg` determines how the recipient obtains a valid CEK, while `enc` uses that CEK to encrypt or decrypt the payload.

A typical JWE protected header:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "billing-enc-key-01"
}
```

Properly read: use **RSA-OAEP-256 to encrypt/protect the CEK for the recipient**; use **AES-256-GCM to encrypt the content with the CEK**. It does not mean the entire payload is passed directly into the RSA operation.

> **Rule of thumb:** `alg` protects or establishes the **key used for the content**; `enc` protects the **content itself**. In JWS, the field name `alg` is instead used to indicate the **signature/MAC** algorithm, so you must clearly determine whether you are handling JWE or JWS.

This document belongs to the **JWE Encryption** section of the *Security - JSON Web Token (JWT)* (`SECURITY_TOKEN_SECURITY_JWT`) module. The principles apply to JWT/JOSE protocols in general, independent of programming language, server platform, and framework.

## 2. What Is the CEK and Where Does It Fit in the Flow?

The CEK is the symmetric key used by the `enc` algorithm. In a JWE, the conceptual flow is:

1. Determine the content encryption algorithm `enc` and the corresponding CEK length.
2. Generate a sufficiently strong random CEK **or** obtain/derive the CEK via the key management method `alg`.
3. If `alg` is a key-protection type, encrypt (wrap/encrypt) the CEK for the recipient; if `alg` uses a direct key or direct key agreement, the encrypted key field may be empty.
4. Use the CEK and required encryption parameters to encrypt the plaintext into ciphertext and produce an authentication tag.
5. The recipient processes `alg` to obtain the right CEK, then uses `enc` to decrypt **and verify integrity** before using the plaintext.

```mermaid
flowchart TD
    P[JWT Plaintext] --> ENC["enc: Content Encryption"]
    CEK["CEK: Content Encryption Key"] --> ENC
    ENC --> C[Ciphertext + IV + authentication tag]
    R["Recipient's key or key information"] --> ALG["alg: Key Management"]
    CEK --> ALG
    ALG --> E["Encrypted key / key agreement info / empty"]
    C --> OUT[JWE]
    E --> OUT
    H["Protected header: alg, enc, ..."] --> OUT
```

The diagram illustrates the flow of roles; it is not an implementation algorithm. With key agreement or direct key methods, the CEK may **be derived/obtained from `alg`**, rather than generated beforehand and passed into `alg`.

### Separation of Responsibilities

| Property | `alg` | `enc` |
| --- | --- | --- |
| Target acted upon | CEK, key used to protect CEK (KEK), or key agreement process | Plaintext/ciphertext of the content |
| Primary goal | Enable the **authorized recipient** to obtain the CEK | Maintain confidentiality and detect unauthorized content modification |
| Sample values | `RSA-OAEP-256`, `A256KW`, `ECDH-ES`, `ECDH-ES+A256KW`, `dir` | `A128GCM`, `A256GCM`, `A128CBC-HS256` |
| Depends on | Key type, recipient's key, key sharing/agreement mechanism | CEK length, IV/nonce, tag, encryption algorithm |
| Common mistake | Mistaking this for the algorithm that directly encrypts the payload | Mistaking this for the algorithm that exchanges or transports the CEK |

A **KEK (Key Encryption Key)** is a key used to *protect the CEK* in key-wrapping methods. KEK and CEK have different functions; in direct methods like `dir` or direct `ECDH-ES`, a separate KEK does not necessarily exist.

## 3. Common `alg` Categories

The name `alg` does not always mean "encrypt the CEK." The JWE standard supports multiple key management models.

| Illustrative `alg` | How the Recipient Obtains the CEK | `encrypted_key` Part in JWE Compact |
| --- | --- | --- |
| `RSA-OAEP-256` | Issuer encrypts CEK with recipient's RSA public key; recipient decrypts CEK with private key | Non-empty |
| `A256KW` | CEK is wrapped with a **256-bit symmetric KEK** using AES Key Wrap | Non-empty |
| `A256GCMKW` | CEK is wrapped with AES-GCM, with wrap IV and tag transmitted in the corresponding header | Non-empty |
| `ECDH-ES+A256KW` | Parties use ECDH to derive a **KEK**, then use AES Key Wrap to protect the CEK | Non-empty |
| `ECDH-ES` | Parties use ECDH and a KDF to **directly derive the CEK** | **Empty** |
| `dir` | A pre-configured symmetric key is **used directly as the CEK** | **Empty** |
| `PBES2-HS256+A128KW` | Derives KEK from a password via PBES2, then wraps CEK with AES Key Wrap; requires controlling password and KDF parameters | Non-empty |

### 3.1. Key encryption / key wrapping

With `RSA-OAEP-256`, `A256KW`, or a similar wrapping method:

- Choose `enc` and generate a CEK of sufficient length for `enc`.
- Use `alg` and the appropriate protection key to produce the **encrypted key**.
- Use that same CEK to encrypt the plaintext with `enc`.
- Upon receipt, decrypt/unwrap the encrypted key first, then decrypt the content.

Example: `alg = A256KW` and `enc = A128GCM` uses a **256-bit KEK** to wrap a **128-bit CEK**. The two values "256" and "128" do not conflict because they refer to two keys serving two different operations.

### 3.2. Direct key agreement

With `alg = ECDH-ES`, the issuer and recipient use an elliptic curve key agreement mechanism and a KDF to arrive at the **same CEK**, without needing to transport a separate encrypted key. Related parameters, such as the ephemeral public key `epk`, reside in the JOSE Header as specified by the algorithm.

If changed to `ECDH-ES+A256KW`, ECDH first produces a **KEK**, and then the KEK wraps a separate CEK; therefore the encrypted key field is **non-empty**. The difference lies in **how the CEK is managed**, not in the `enc` algorithm.

### 3.3. Direct encryption

With `alg = dir`, both ends already share an appropriate symmetric key and **this key itself is the CEK**, so there is no CEK wrapping step and no encrypted key. The `enc` field is still mandatory because it specifies how to use that CEK to encrypt the content.

For example, `dir` combined with `A256GCM` requires a directly used symmetric key of **256 bits**. Distributing and protecting the shared key lies outside JWE itself; anyone holding this key can both decrypt and produce valid new ciphertexts.

## 4. `enc`: The Algorithm Directly Protecting the Payload

In JWE, `enc` defines the **authenticated content encryption** method. It may use an AEAD algorithm such as AES-GCM or an encryption + MAC combination per the JWA standard. Upon decryption, the system must successfully verify the authentication tag before accepting the plaintext.

| Illustrative `enc` | How Content Is Protected | CEK Length |
| --- | --- | --- |
| `A128GCM` | AES-GCM with 128-bit key | 128 bits |
| `A192GCM` | AES-GCM with 192-bit key | 192 bits |
| `A256GCM` | AES-GCM with 256-bit key | 256 bits |
| `A128CBC-HS256` | AES-128-CBC combined with HMAC-SHA-256 per JWA construction | **256 bits** (split into MAC and encryption parts) |
| `A256CBC-HS512` | AES-256-CBC combined with HMAC-SHA-512 per JWA construction | **512 bits** (split into MAC and encryption parts) |

Example `A256GCM`:

- CEK: 256 bits.
- IV/nonce in JWE AES-GCM: 96 bits (12 bytes).
- Authentication tag: 128 bits (16 bytes).
- Output consists of ciphertext and tag, used together with the protected header in the authentication process according to the JWE structure.

**The IV/nonce is not the CEK** and is not the `encrypted_key` field. When using AES-GCM, **do not reuse an IV with the same CEK** as doing so can break the security of both encryption and authentication. Use a secure random generator / IV generation mechanism compliant with the JOSE library and algorithm policy.

Note: numeric suffixes in algorithm names **do not always describe the same property**. In `RSA-OAEP-256`, "256" refers to the SHA-256 hash function of OAEP; in `A256GCM`, "256" is the AES key size; in `A128CBC-HS256`, the total CEK is 256 bits long. You cannot verify key compatibility merely by comparing numbers in algorithm names.

## 5. How Do the Two Algorithms Combine to Produce Compact JWE?

**JWE Compact Serialization** always has five components, separated by dots:

```text
BASE64URL(protected-header)
.BASE64URL(encrypted-key)
.BASE64URL(iv)
.BASE64URL(ciphertext)
.BASE64URL(authentication-tag)
```

In practice, the string sits **on a single line**:

```text
protected-header.encrypted-key.iv.ciphertext.tag
```

Meaning:

| Position | Component | Primarily Related To |
| --- | --- | --- |
| 1 | Protected header: contains `alg`, `enc`, possibly `kid`, `epk`, ... | Both `alg` and `enc` |
| 2 | Encrypted key: encrypted/wrapped CEK, **or empty string** for certain `alg` values | `alg` |
| 3 | IV/nonce of the content encryption operation | `enc` |
| 4 | Ciphertext of the plaintext | `enc` |
| 5 | Authentication tag of the content encryption operation | `enc` |

In Compact Serialization, the header at position 1 is the **protected header**, authenticated together with the ciphertext according to the JWE mechanism. The header can be **read** by anyone holding the token; JWE does not encrypt the header.

Specifically, an empty `encrypted_key` field is **valid** when `alg = dir` or direct `alg = ECDH-ES`. Therefore, a JWE with `dir` typically has **two consecutive dots** between the protected header and the IV:

```text
protected-header..iv.ciphertext.tag
```

Do not conclude a token is malformed solely because the second field is empty. Read `alg` and verify the structure against the permitted algorithm.

### Example A — Encrypting the CEK with RSA, encrypting the payload with AES-GCM

Protected header:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "recipient-rsa-2026-01"
}
```

Illustrative process:

```text
[Plaintext JWT]
     |
     | 1. Generate random 256-bit CEK
     | 2. AES-256-GCM(CEK, IV, plaintext, AAD)
     v
[Ciphertext + authentication tag]
     
[CEK] -- RSA-OAEP-256 with recipient public key --> [Encrypted key]

Recipient:
    RSA private key -> decrypt encrypted key -> CEK
    CEK + IV + tag + AAD -> AES-GCM authenticate and decrypt -> plaintext
```

RSA protects the **CEK**, AES-GCM protects the **payload**. The RSA key is not the AES-GCM key.

### Example B — Using a symmetric key directly

Protected header:

```json
{
  "alg": "dir",
  "enc": "A256GCM",
  "kid": "shared-key-v3"
}
```

Both ends already possess a securely distributed 256-bit symmetric key:

```text
sharedKey256 = CEK
AES-256-GCM(CEK, IV, plaintext, AAD) -> ciphertext + tag
encrypted_key = ""  // No separately wrapped CEK
```

Here `dir` does not mean "unencrypted payload"; encryption still occurs via `enc = A256GCM`. Operationally, ensure the shared key is restricted to the proper parties, has an appropriate lifecycle, and never reuses an IV with the same key.

### Example C — Direct ECDH key agreement

The protected header illustrates the principle; the ephemeral public key values below are only **structural placeholders** and not a valid key for execution:

```json
{
  "alg": "ECDH-ES",
  "enc": "A128GCM",
  "epk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<base64url-public-coordinate-x>",
    "y": "<base64url-public-coordinate-y>"
  }
}
```

The issuer uses an ephemeral ECDH key and the recipient's public key so both parties derive the same 128-bit CEK through an appropriate KDF process; `encrypted_key` is empty. The ECDH private key is not transmitted in the token.

If `alg` is changed to `ECDH-ES+A256KW`, the process derives a **256-bit KEK** from ECDH, then uses the KEK to wrap a CEK suitable for `enc`. The encrypted key part is then non-empty.

## 6. What Guides the Choice of `alg` and `enc`?

### 6.1. Choosing `alg` by key management boundaries

Determine:

- **Who is permitted to decrypt the token?** Does a single receiving service have its own public/private key, or do multiple services hold a symmetric key?
- **What key material is available?** RSA, ECDH, symmetric KEK, or a directly used CEK?
- **Should the sender know the private/decryption key?** When encrypting for a single recipient using a public key, the sender does not need to know the recipient's private key.
- **Are multiple recipients required?** JWE JSON Serialization can represent multiple recipients, using a single ciphertext while providing separate key management material for each recipient. You must design and test the support of each `alg`.

For example, when sending a token to a service where only that service may decrypt, public-key key management algorithms can simplify key distribution. When two services already share a secure symmetric key, `dir` or key wrapping may be considered depending on the operational model. The choice cannot rely solely on an algorithm name sounding "stronger."

### 6.2. Choosing `enc` by protection level and interoperability

Evaluate:

- Whether both issuer and recipient support the same content algorithm and CEK length.
- Whether the IV/nonce generation method and reuse controls meet algorithm requirements.
- Processing cost, token size, and the system's cryptographic policy.
- Whether the JOSE library properly performs decryption **with tag authentication**.

**AES-GCM** is a common choice when libraries and platforms properly support it. For CBC-HMAC combinations, use the exact construction defined in JWA; do not manually combine AES-CBC and HMAC with custom code.

### 6.3. Illustrative configuration pairs

| `alg` | `enc` | Primary Meaning |
| --- | --- | --- |
| `RSA-OAEP-256` | `A256GCM` | Encrypt CEK with RSA public key; content uses AES-256-GCM |
| `A256KW` | `A128GCM` | 256-bit AES KEK wraps 128-bit AES-GCM CEK |
| `ECDH-ES` | `A256GCM` | ECDH/KDF directly derives 256-bit CEK |
| `ECDH-ES+A256KW` | `A128GCM` | ECDH derives 256-bit KEK; KEK wraps 128-bit CEK |
| `dir` | `A256GCM` | Shared symmetric key used directly as 256-bit CEK |

These pairs are **examples of roles and key compatibility**, not a default allowlist. The system must decide the approved algorithm list based on security policy, applicable regulations, and party capabilities.

## 7. Differences Between `alg` in JWE and `alg` in JWS

**Same field name `alg`, different cryptographic target.**

| JOSE Format | Header Example | Function of `alg` |
| --- | --- | --- |
| **JWS** | `{"alg":"ES256","typ":"JWT"}` | Specifies the signature/MAC verification algorithm for the payload |
| **JWE** | `{"alg":"RSA-OAEP-256","enc":"A256GCM"}` | Specifies the CEK management algorithm; `enc` specifies the content encryption algorithm |

A JWT requiring both issuer source authentication and content confidentiality typically uses a **nested JWT**, for example signing a JWS first and then encrypting the JWS with JWE:

```mermaid
flowchart LR
    A[Claims] --> B["JWS: alg = ES256"]
    B --> C["JWE: alg = RSA-OAEP-256"]
    C --> D["JWE: enc = A256GCM"]
    D --> E[Recipient]
    E --> F[Decrypt JWE]
    F --> G[Verify JWS]
    G --> H[Validate claims / authorization]
```

Read accurately: `ES256` signs the claims; `RSA-OAEP-256` protects the CEK; `A256GCM` encrypts the signed JWS.

JWE provides confidentiality and integrity authentication of the encrypted data. **Successful JWE decryption does not by itself prove who issued the claims** the way a JWS signature verified against the issuer's key does. If the business logic requires authenticating the issuer, an appropriate mechanism must be added. After decryption and signature verification (if any), you must still validate `iss`, `aud`, `exp`, `nbf`, permission scopes, and usage context.

## 8. Configuration Errors and Attacks Commonly Related to These Two Fields

| Error or Misconception | Impact | Mitigation |
| --- | --- | --- |
| Treating JWE `alg` as the payload encryption algorithm | Using the wrong key or misunderstanding the protection model | Separate CEK management from content encryption |
| Believing `RSA-OAEP-256` protects the plaintext directly | Incorrect data flow and input size design | Let the JOSE library protect the CEK with RSA and encrypt the payload with `enc` |
| Letting the token arbitrarily dictate `alg`/`enc` | May accept out-of-policy configurations or cause algorithm confusion | Configure an allowlist of permitted algorithms, bound to the right keys and context |
| Using `kid` or a URL from the header to automatically fetch arbitrary keys | Risk of using untrusted keys or accessing unintended sources | Select keys from a trusted store, restricting identifiers and key sources |
| Accepting plaintext before verifying the authentication tag | Unauthenticated data may enter processing | Use authenticated decryption; only process plaintext after verification succeeds |
| Reusing an AES-GCM IV/nonce with the same CEK | Can break confidentiality and integrity | Enforce a standard-compliant IV strategy and prevent reuse |
| Using `dir` while broadly distributing the shared CEK | Increases the number of systems capable of decrypting and forging JWEs | Restrict key scope, manage lifecycle, and separate environments |
| Treating encryption as a substitute for signatures or claim checks | May trust data from unwanted sources or accept tokens for the wrong audience | Authenticate origin when needed; validate issuer, audience, expiration, and permissions |

**Principles to keep fixed:**

1. Use a trusted JOSE library; do not implement key wrapping, AEAD, or tag construction yourself.
2. The recipient must **actively configure** allowed `alg`, `enc`, and key sets rather than blindly trusting the header.
3. Bind key usage purpose to the algorithm and context; do not mix signing keys, CEK-management keys, and CEKs just because they can all be represented as bytes.
4. Reject tokens when algorithm, key, structure, tag, or claim rules are invalid. Do not automatically "fall back" to a weaker algorithm.
5. The JWE header is **not confidential**. Do not put passwords, private keys, or sensitive data into `kid`, `epk`, or header extensions.
6. `RSA1_5` and legacy, weak, or non-compliant configurations should not be used for new designs. Choose algorithms according to standards and organization-approved security guidelines.

## 9. Language-Agnostic Pseudocode Example

The code below illustrates the concept; function names and arguments do not represent a specific API:

```text
// ISSUER
claims = {
    "iss": "https://issuer.example",
    "sub": "user-42",
    "aud": "billing-api",
    "exp": unixNow() + 300
}

jwe = JOSE.encrypt(
    plaintext = serialize(claims),
    recipientKey = billingServicePublicKey,
    keyManagementAlgorithm = "RSA-OAEP-256", // alg
    contentEncryptionAlgorithm = "A256GCM",  // enc
    keyId = "billing-enc-key-01"
)

// RECIPIENT
plaintext = JOSE.decryptAndAuthenticate(
    token = jwe,
    trustedRecipientPrivateKey = billingServicePrivateKey,
    allowedKeyManagementAlgorithms = ["RSA-OAEP-256"],
    allowedContentEncryptionAlgorithms = ["A256GCM"]
)

claims = parseClaims(plaintext)
validateIssuerAudienceExpiryAndAuthorization(claims)
```

A proper JOSE library handles steps such as generating the CEK, generating the IV, encrypting the payload, managing `encrypted_key`, constructing AAD, and verifying the authentication tag. The integrator is still responsible for configuring the right keys, algorithm allowlist, and token validation rules.

Also remember: JWE encryption **does not prevent replay** when an attacker obtains the entire valid bearer token. Protecting tokens from theft, limiting lifetimes, controlling logs, and using sender-constrained tokens where appropriate are independent controls.

## 10. Self-Check Questions

1. With `{"alg":"RSA-OAEP-256","enc":"A256GCM"}`, which algorithm encrypts the payload? **`A256GCM`**; RSA-OAEP-256 protects the CEK.
2. Why can `{"alg":"dir","enc":"A256GCM"}` have an empty `encrypted_key` component? **Because the symmetric key is used directly as the CEK**; there is no separate CEK to wrap.
3. Do `A256KW` and `A128GCM` have a length conflict? **No**; the KEK is 256 bits long, while the CEK used by AES-GCM is 128 bits long.
4. What is the difference between `ECDH-ES` and `ECDH-ES+A256KW`? **Directly deriving the CEK** versus **deriving a KEK to wrap a CEK**.
5. Will changing `enc` from `A128GCM` to `A256GCM` while keeping everything else unchanged always succeed? **No**; the CEK must have the right length and both sender and recipient must support and allow the same algorithm.
6. Is successful JWE decryption sufficient to prove the JWT was signed by a valid issuer? **No**; if origin authentication is required, the signature or corresponding origin-authentication mechanism must be verified.

## 11. Design Checklist

- [ ] Clearly identified who holds the key to receive or derive the CEK and who is permitted to decrypt.
- [ ] Selected `alg` according to the appropriate key distribution, agreement, or protection model.
- [ ] Selected `enc` according to content encryption requirements and corresponding CEK length.
- [ ] Distinguished CEK, KEK, IV/nonce, encrypted key, ciphertext, and authentication tag.
- [ ] Controlled algorithms and keys via an allowlist on the recipient side.
- [ ] Ensured decryption must successfully authenticate the tag before using plaintext.
- [ ] Met IV/nonce, key management, and key rotation requirements.
- [ ] If issuer origin authentication is needed, included a signature verification step or equivalent mechanism.
- [ ] Validated issuer, audience, expiration, permissions, and business constraints after decryption.

**Conclusion:** In JWE, `alg` defines **how the CEK is managed**, whereas `enc` defines **how the CEK is used to encrypt and authenticate the content**. A sound design must select and validate **both** parameters while maintaining clear boundaries between key management, payload protection, and issuer source authentication.

### Standard References

- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
