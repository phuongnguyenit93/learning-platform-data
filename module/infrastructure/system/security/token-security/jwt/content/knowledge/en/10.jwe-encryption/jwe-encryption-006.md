# Key Distribution for One or Multiple Recipients

## 1. CEK Distribution Is the Central Problem of JWE

In JSON Web Encryption (JWE), the **CEK (Content Encryption Key)** is the key directly used to encrypt content under the `enc` algorithm. The recipient needs to obtain the exact CEK to authenticate and decrypt the ciphertext.

The `alg` parameter determines how the CEK is delivered, protected, or derived. Depending on the model, the issuer may:

- Encrypt the CEK using the recipient's public key.
- Wrap the CEK with a symmetric KEK securely shared between both parties.
- Use ECDH and a KDF to derive a KEK and then wrap the CEK.
- Directly use a shared key or a CEK derived per the key management algorithm.

For **a single recipient**, JWE Compact Serialization is typically sufficient. For **multiple recipients that all need to read the same content**, JWE General JSON Serialization allows encrypting the content once with one CEK, then creating separately protected key entries for each recipient.

This lesson belongs to the **JWE Encryption** section of the **Security - JSON Web Token (JWT)** (`SECURITY_TOKEN_SECURITY_JWT`) module. The content applies to JWT/JOSE standards generally, independent of programming language and framework.

## 2. Single Recipient: Distributing the CEK Using the Recipient's Key

### 2.1. Encrypting the CEK with a public key

A common model is that the recipient has an asymmetric key pair:

- **Public key:** used by the issuer to encrypt the CEK.
- **Private key:** held exclusively by the authorized recipient to decrypt the CEK.

Example with `alg = RSA-OAEP-256` and `enc = A256GCM`:

1. The issuer generates a random 256-bit CEK per A256GCM requirements.
2. The issuer generates an IV/nonce and encrypts the plaintext with the CEK using AES-256-GCM.
3. The issuer uses the recipient's RSA public key to protect the CEK per RSA-OAEP-256.
4. The JWE carries the protected header, encrypted key, IV, ciphertext, and authentication tag.
5. The recipient uses the corresponding private key to recover the CEK, then authenticates and decrypts the content.

```mermaid
flowchart TD
    P[Plaintext] --> E[Encrypt content with CEK]
    C[Random CEK] --> E
    C --> R[Encrypt CEK with recipient public key]
    R --> EK[Encrypted key]
    E --> OUT[Assemble JWE]
    EK --> OUT
    OUT --> IN[Recipient receives JWE]
    IN --> D[Private key recovers CEK]
    D --> V[Verify tag and decrypt]
    V --> OK[Accept plaintext]
```

The issuer does not need to know the recipient's private key. This reduces the need to share decryption secrets across multiple systems. However, the public key must have an authenticated origin and be bound to the right recipient identity; picking up an attacker's public key by mistake can result in content being encrypted for the wrong party.

### 2.2. Using a symmetric KEK

If two systems already have a KEK (Key Encryption Key) distributed over a trusted channel, `A256KW` or an appropriate wrapping algorithm can be used:

- The issuer generates a per-JWE CEK.
- Uses the recipient's KEK to wrap the CEK.
- The recipient uses the same KEK to unwrap the CEK.
- The CEK is then used by `enc` to authenticate and decrypt the content.

This approach is often suitable when services already have symmetric key management infrastructure. In return, both sides must protect the KEK, control access permissions, and coordinate rotation.

### 2.3. ECDH-ES with a single recipient

With direct `ECDH-ES`, the issuer and recipient use ECDH together with a JWA-compliant KDF to derive the CEK. With `ECDH-ES+A256KW`, ECDH/KDF produces a KEK, and the KEK wraps a separate CEK.

The private key is never sent in the JWE. Required public key parameters, such as `epk`, are represented in the JOSE Header per the standard. Do not directly use raw ECDH output as a CEK or KEK; you must use the KDF and contextual parameters per JWA.

## 3. How Do Single-Recipient and Multi-Recipient Differ?

A Compact JWE has exactly one encrypted key field and represents only one recipient. JWE JSON Serialization supports one or multiple recipients.

| Format | Representation | Number of Recipients |
| --- | --- | ---: |
| JWE Compact Serialization | Five parts separated by dots | One |
| JWE Flattened JSON Serialization | Fields `protected`, `header`, `encrypted_key`, `iv`, `ciphertext`, `tag` in a single JSON object | One |
| JWE General JSON Serialization | Has a `recipients` array, each element having its own `header` and `encrypted_key` | One or more |

With JSON Serialization:

- `protected` contains the Base64url-encoded protected header.
- `unprotected` may contain shared unprotected headers.
- Each item in `recipients` represents a recipient, which may carry its own `header` and `encrypted_key`.
- `iv`, `ciphertext`, and `tag` are shared content components.
- `aad` may carry additional AAD per RFC 7516.

In the multi-recipient model, typically **a single CEK is used to encrypt the content once**. That CEK is then protected separately for each recipient. Hence, a JWE can have multiple encrypted keys while having only one ciphertext.

## 4. Multiple Recipients: One Ciphertext, Multiple Encrypted Keys

Suppose an organization needs to send the same encrypted message to three authorized reading services: Billing, Audit, and Archive.

The flow can be:

1. The issuer generates a random CEK.
2. Uses the CEK and `enc` algorithm to encrypt the plaintext once, producing ciphertext and tag.
3. Uses Billing's key to protect the CEK, creating the first encrypted key.
4. Uses Audit's key to protect the same CEK, creating the second encrypted key.
5. Uses Archive's key to protect the same CEK, creating the third encrypted key.
6. Places the three recipient entries and shared encrypted content into JWE General JSON Serialization.
7. Each service uses its own key to recover the same CEK, then verifies the tag and decrypts the same content.

```mermaid
flowchart TD
    P[Plaintext] --> E[Encrypt once]
    K[Shared CEK] --> E
    K --> A[Protect CEK for Billing]
    K --> B[Protect CEK for Audit]
    K --> C[Protect CEK for Archive]
    E --> CT[Shared ciphertext + IV + tag]
    A --> KA[Billing encrypted key]
    B --> KB[Audit encrypted key]
    C --> KC[Archive encrypted key]
    CT --> J[JWE General JSON]
    KA --> J
    KB --> J
    KC --> J
```

Each recipient receives the same ciphertext yet has an encrypted key entry created under its corresponding key and key management algorithm. A recipient does not need to know the keys of other recipients.

### 4.1. JWE General JSON Serialization example

The structural example below uses placeholders and is not a practically decryptable JWE:

```json
{
  "protected": "eyJlbmMiOiJBMjU2R0NNIn0",
  "recipients": [
    {
      "header": {
        "alg": "RSA-OAEP-256",
        "kid": "billing-recipient-key-v3"
      },
      "encrypted_key": "<encrypted-cek-for-billing>"
    },
    {
      "header": {
        "alg": "A256KW",
        "kid": "audit-kek-v5"
      },
      "encrypted_key": "<wrapped-cek-for-audit>"
    },
    {
      "header": {
        "alg": "ECDH-ES+A256KW",
        "kid": "archive-recipient-key-v2",
        "epk": {
          "kty": "EC",
          "crv": "P-256",
          "x": "<ephemeral-public-x>",
          "y": "<ephemeral-public-y>"
        }
      },
      "encrypted_key": "<wrapped-cek-for-archive>"
    }
  ],
  "iv": "<base64url-iv>",
  "ciphertext": "<base64url-ciphertext>",
  "tag": "<base64url-authentication-tag>"
}
```

In the example:

- The protected header contains only `enc` because all recipients share the same content encryption algorithm.
- `alg` and `kid` are placed inside each recipient's header because each party may use a different key management mechanism and key.
- Recipient Archive uses `ECDH-ES+A256KW` and therefore includes the `epk` parameter as required by the algorithm.
- Ciphertext, IV, and tag appear only once and are shared across all recipients.

This is an illustrative structure showing field organization. In implementation, perform compliant Base64url encoding, generate valid key values, and respect header placements permitted by RFC 7516/JWA.

### 4.2. How does the recipient process it?

Each recipient needs to:

1. Identify the recipient entry intended for it according to the configured key policy.
2. Verify whether the `alg` algorithm is in the allowlist.
3. Select a trusted key by `kid` or configured mapping mechanism.
4. Use that key to decrypt/unwrap the encrypted key or derive the CEK per `alg`.
5. Use the CEK along with `enc`, IV, ciphertext, tag, and AAD to authenticate and decrypt.
6. Only use the plaintext when authentication succeeds.

A General JWE can contain many recipient entries; a recipient typically only needs to process the entry matching its own key. If no matching key exists or the tag is invalid, reject the JWE.

## 5. Choosing Key Management Algorithms for Multiple Recipients

With a single shared ciphertext, each recipient needs a way to obtain **the exact same CEK**. Therefore, the key management algorithms must support protecting an existing CEK individually for each recipient.

| Model | Suitable for Multiple Recipients in the Same JWE? | How It Works |
| --- | --- | --- |
| RSA-OAEP-256 | Yes | Encrypts the same CEK individually for each recipient's public key |
| AES Key Wrap (`A128KW`, `A192KW`, `A256KW`) | Yes | Uses each recipient's own KEK to wrap the same CEK |
| ECDH-ES+A128KW / A192KW / A256KW | Yes | Each recipient agrees on a KEK and wraps the same CEK |
| `dir` | Not suitable for multi-recipient model | Shared key is used directly as CEK; no separate CEK to wrap per party |
| Direct ECDH-ES | Not suitable for multi-recipient model | Each direct agreement derives a CEK; different CEKs cannot be used for the same ciphertext |

In JWE multi-recipient handling, direct algorithms `dir` and direct `ECDH-ES` must not be used for multiple recipients within the same JWE. When multiple recipients are needed, use a method capable of protecting the same CEK individually for each party, or generate a separate JWE per recipient.

Do not confuse each recipient using a different `alg` algorithm with each recipient having a different payload. Within a single General JWE, the encrypted content is shared.

## 6. Distributing and Authenticating Recipient Keys

A public key does not need to be kept secret, yet **it must be verified to genuinely belong to the intended recipient**. If the issuer encrypts the CEK for a public key substituted by an attacker, the JWE can still be cryptographically valid, yet only the attacker can decrypt it.

### 6.1. Common key sources

- **Trusted configured JWKS endpoint:** retrieve public keys via an authenticated discovery process bound to the recipient identity.
- **Digital certificates:** verify certificate chain, validity period, key usage, subject, and trust policy.
- **Internal key store or KMS:** map service identity to key version and key usage permissions.
- **Shared symmetric keys:** distribute via a secure secrets management channel with restricted access.

Fields such as `kid`, `jku`, `x5u`, `jwk`, or `x5c` can appear in the JOSE Header. Do not treat key data or URLs obtained from a token as trustworthy by default:

- `kid` is only a key selection identifier/hint, not proof of authentication.
- Never automatically fetch `jku` or `x5u` URLs supplied by an untrusted token. Doing so can cause SSRF or make the system load keys from an attacker's source.
- If using a JWKS URL, pre-configure permitted sources, authenticate the connection, verify issuer/recipient identity, and control caching.
- If using embedded `jwk` or `x5c` in a token, verify the key/certificate against a configured trust anchor and policy; do not trust it merely because the data sits in the header.

### 6.2. Separating keys by purpose

Do not mix:

- Private keys for signing JWS.
- Private keys for decrypting JWE.
- KEKs used to wrap CEKs.
- CEKs used to encrypt content.

Separating keys by purpose, environment, and recipient reduces the blast radius when a key is compromised. Unwrap or decryption permissions should be scoped by workload identity and the principle of least privilege.

## 7. Managing the Recipient Lifecycle

Key distribution does not end when a JWE is issued. The recipient list and their keys have their own lifecycle.

### 7.1. Adding a recipient

In the shared-ciphertext model, adding a new recipient requires creating a recipient entry containing an encrypted key that protects the same CEK for that party. This requires the actor performing it to have access to the CEK or an authorized key management service to carry out the operation.

JWE JSON Serialization does not include the entire `recipients` array in the content encryption AAD. Therefore, the content tag is not a signature authenticating the recipient list. Unprotected headers and recipient entries must be handled according to the system's trust boundaries. Never rely solely on the authentication tag to prove the recipient list was approved by the issuer.

If policy requires verifying who is authorized to receive the content, a separate mechanism to control and authenticate recipient metadata is needed. For instance, an envelope containing the intended recipient list can be signed and the recipient required to check its own identity. However, any recipient that has already decrypted the CEK can always share the CEK or plaintext externally; metadata signatures cannot prevent a valid recipient from intentionally leaking data.

### 7.2. Removing or revoking a recipient

Deleting an entry from a JSON document does not revoke JWEs that the recipient has already received earlier. They may have already saved the encrypted key, CEK, or plaintext.

To stop granting decryption access to a recipient for **future issued content**:

1. Remove the recipient from the issuance policy.
2. Issue a new JWE with a new CEK.
3. Protect the new CEK only for the remaining authorized recipients.
4. Revoke or disable the old recipient key if it was compromised or is no longer needed.
5. Maintain application-layer token/session revocation if old tokens would still be accepted.

To exclude a recipient from content already issued, the content must be re-encrypted with a new CEK and the new CEK granted only to the remaining recipients. Even then, plaintext that the former recipient already saved or copied cannot be revoked.

### 7.3. Recipient key rotation

A rotation process typically includes:

1. Registering the recipient's new key version via a trusted source.
2. Updating the issuer to use the new public key/KEK for new JWEs.
3. Keeping the old key in decrypt-only mode while old tokens remain valid or still need processing.
4. Monitoring tokens still depending on the old key version.
5. Disabling or destroying the old key per retention policy and recovery requirements.

If a recipient's private key is compromised, evaluate JWEs previously issued to the corresponding public key. An attacker can decrypt stored JWEs if they were protected by the compromised private key and the CEK lacks an additional protection layer.

## 8. What Are the Limitations of a Multi-Recipient JWE?

### 8.1. Every successful recipient reads the same plaintext

A General JWE shares a single ciphertext. Therefore, every recipient capable of recovering the CEK can decrypt the exact same content.

Do not use a multi-recipient JWE to express different authorization levels, such as:

- Billing is permitted to read payment details.
- Audit is only permitted to read audit metadata.
- Archive is only permitted to read anonymized data.

If each party is only permitted to read a distinct subset of data, create separate payloads and JWEs per permission group or serve data through an access-controlled API.

### 8.2. Adding a recipient is not the same as issuer authentication

A recipient's ability to decrypt a JWE proves it holds a matching key and the content passed authentication checks. It does not by itself prove the issuer's identity.

If both confidentiality and origin authentication are needed, sign a JWS first and then encrypt the JWS inside JWE. If recipient policy also needs protection, sign or authenticate recipient metadata separately and verify against the recipient identity.

### 8.3. More recipients increase risk scope

Each additional recipient increases the number of keys, endpoints, access permissions, and revocation processes to manage. A recipient can store the CEK or plaintext, meaning the data is no longer entirely under the issuer's control.

Limit the recipient list to parties that genuinely need to read the content, audit permissions periodically, and avoid placing unnecessary systems into the same decryption group.

## 9. When Should Separate JWEs Be Created per Recipient?

| Need | Typically Appropriate Choice | Reason |
| --- | --- | --- |
| Multiple parties need to read the same content with equivalent access rights | One General JSON JWE with multiple recipients | One ciphertext, multiple encrypted keys |
| Each party may only view different data | Separate JWE per recipient or permission group | Each payload and CEK can be independent |
| Want to use Compact JWE for each party | One Compact JWE per recipient | Compact represents one recipient |
| Need to isolate key compromise per recipient | Separate JWE or appropriate CEK partitioning | Reduces the blast radius of one CEK |
| Recipients have different lifecycles and access lifetimes | Separate JWE or controlled reference token | Easier to issue, revoke, and manage distinct policies |
| Large payload for the same recipient group | One General JWE can reduce repeated content encryption | Content is encrypted only once; must weigh recipient complexity |

Creating separate JWEs can increase total size and encryption cost, yet offers better isolation. There is no universal choice for every scenario; base the decision on trust boundaries and the independence of access permissions.

## 10. Pseudocode Example Issuing JWE for Multiple Recipients

The code below illustrates concepts and responsibilities only. Function names do not represent a specific library API.

```text
// ISSUER
recipients = [
    {
        id: "billing",
        key: trustedBillingPublicKey,
        alg: "RSA-OAEP-256"
    },
    {
        id: "audit",
        key: trustedAuditKEK,
        alg: "A256KW"
    },
    {
        id: "archive",
        key: trustedArchivePublicKey,
        alg: "ECDH-ES+A256KW"
    }
]

// Library generates one CEK and encrypts plaintext once.
// Each recipient gets its own encrypted_key protecting the same CEK.
jwe = JOSE.encryptForMultipleRecipients(
    plaintext = serialize(payload),
    recipients = recipients,
    contentEncryptionAlgorithm = "A256GCM",
    serialization = "general-json"
)

// BILLING RECIPIENT
entry = selectRecipientEntry(jwe, trustedBillingKeyId)

plaintext = JOSE.decryptAndAuthenticate(
    jwe = jwe,
    recipientEntry = entry,
    recipientKey = billingPrivateKey,
    allowedAlgs = ["RSA-OAEP-256"],
    allowedEncs = ["A256GCM"]
)

// Process only after tag verification succeeds.
process(plaintext)
```

In practice, the JOSE library handles generating the CEK, encrypting content, protecting the CEK per recipient, and building the JSON Serialization. The application must supply the authenticated recipient list, trusted keys, and allowed algorithm policy.

## 11. Key Distribution Checklist

- [ ] Determined whether one or multiple recipients need to read the same content.
- [ ] If single recipient, selected Compact or Flattened JSON appropriately.
- [ ] If multiple recipients, selected JWE General JSON Serialization.
- [ ] One CEK is used to encrypt the shared content; each recipient has its own CEK protection mechanism.
- [ ] Never use `dir` or direct `ECDH-ES` for multiple recipients inside the same JWE.
- [ ] Recipient public keys and certificates are authenticated through a trusted source.
- [ ] `kid`, `jku`, `x5u`, `jwk`, and `x5c` are not trusted by default merely for appearing in the header.
- [ ] Signing keys, decryption keys, KEKs, and CEKs are separated by purpose.
- [ ] Recipients are granted unwrap/decryption permissions only when strictly needed.
- [ ] Evaluated the impact of adding, removing, revoking, or rotating recipients.
- [ ] Understood that every successful recipient reads the same plaintext and can store or share it.
- [ ] If recipient list protection is required, implemented separate metadata authentication rather than relying solely on the content tag.
- [ ] If permissions or payloads differ across parties, considered separate JWEs per recipient/group.
- [ ] Defined policies for old tokens, old key versions, and private key/KEK/CEK compromise incidents.

**Conclusion:** JWE allows distributing the same content to multiple recipients by encrypting the payload once with one CEK, then protecting the CEK individually per party in General JSON Serialization. This saves repeated content encryption work, yet every successful recipient can read the same plaintext. Authenticating recipient keys, managing lifecycles, enforcing access control, and choosing between one multi-recipient JWE or multiple separate JWEs must be grounded in actual trust boundaries.

### Standard References

- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
