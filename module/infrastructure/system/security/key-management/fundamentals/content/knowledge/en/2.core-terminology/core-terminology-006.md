# Keying Material: Cryptographic Key Material and How to Protect It

> **Chapter:** Core Terminology  
> **Lesson:** Keying material  
> **Module Scope:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — key management from generation, provisioning, storage, usage, and rotation to revocation and destruction; connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

## 1. What Is Keying Material?

**Keying material** is the set of cryptographic values, data, or information required to establish, operate, or maintain a key-usage relationship in a system. In many contexts, this term encompasses **cryptographic keys** and several values directly tied to generating, exchanging, deriving, or using keys. The exact scope varies by standard, protocol, and API.

Example: an application encrypts an order with AES-GCM using a 256-bit AES key (**Data Encryption Key – DEK**), an IV/nonce, and associated data AAD. The AES key is **secret keying material**; the IV/nonce is a mandatory parameter for the encryption operation to execute correctly, yet usually **does not need to be secret**; AAD is authenticated data, **not a key**. A KMS can protect the DEK using a **Key Encryption Key – KEK** and additionally store a key identifier, version, and policy.

Key point to remember: **not everything related to a key needs to be kept secret, yet each item must be protected according to its own properties**.

### Learning Outcomes

After this lesson, you can:

- Explain the differences among *key*, *keying material*, *key material*, *secret*, *public key*, *wrapped key*, and *key identifier*.
- Identify plaintext secret keying material, protected material, and public data in a cryptographic flow.
- Distinguish entropy, key length, IV/nonce, salt, AAD, seed, and KDF inputs/outputs.
- Design generation, usage, rotation, auditing, and destruction of keying material with KMS/HSM.
- Point out the risks of storing keys in source code, logs, databases, or long-lived caches.

## 2. Distinguishing Easily Confused Terms

| Term | Meaning | Must Be Kept Secret? |
|---|---|---|
| **Cryptographic key** | Value governing encryption, decryption, signing, verification, MAC, or another cryptographic operation. | Depends on type: symmetric keys and private keys must be secret; public keys can be broadly distributed. |
| **Key material** | In many KMS documents, the actual bytes/object constituting a key, distinct from name, alias, and configuration. | Depends on key type; not automatically synonymous with secret key. |
| **Keying material (broad sense)** | Keys and cryptographic data related to establishing, deriving, exchanging, protecting, and using keys. | Depends on component and applicable standard. |
| **Secret** | Any value needing confidentiality: passwords, tokens, private keys, symmetric keys, shared secrets, etc. | Yes. Yet not every secret is a cryptographic key. |
| **Plaintext key / raw key bytes** | A secret key in directly usable form, not protected by a storage-layer wrapping mechanism. | Yes, must be strictly controlled. |
| **Wrapped / encrypted key** | Key material encrypted under another protecting key (typically a KEK). | Can be stored alongside ciphertext if wrapping is secure, yet integrity, policy, and metadata still need protection. |
| **Key ID / alias / key reference** | Logical identifier of a key managed by KMS. | Usually not secret; knowing the ID **does not mean** having permission to use the key. |
| **Key metadata** | Algorithm, purpose, owner, creation date, version, state, policy. | Usually not key material; still requires integrity and modification permission protection. |

There are two common ways the terminology is used:

1. In academic discussions, *keying material* can be a broad term for keys and info needed to establish a cryptographic relationship.
2. In KMS/HSM documentation, *key material* usually refers to **the key value stored inside the service**, while *key ID*, *alias*, or policy are separate management information.

Therefore, when designing APIs or reading provider documentation, ask: "Does **Key material** here mean exportable key bytes, a non-exportable key object, or just a reference to a key?"

### Brief Example

```text
kmsKeyId       = "orders-prod"             # reference/metadata
kekMaterial    = [secret key in KMS]       # key material, non-exportable
dekPlaintext   = [32 AES bytes]            # secret keying material
dekWrapped     = [wrapped DEK]             # protected keying material
iv             = [12 bytes for AES-GCM]    # nonce/IV, usually public
ciphertext     = [ciphertext + GCM tag]    # cryptographic output
tenantId       = "tenant-42"               # metadata/AAD, not a key
```

Even if an IV or salt may be considered *keying*-supporting info in a specific standard, **do not treat them like secret keys**. Each field must clearly specify its role, uniqueness/randomness requirements, access permissions, and retention period.

## 3. Types of Keying Material in Practice

### 3.1. Symmetric Keys

**Symmetric keys** share a single secret value for corresponding operations, such as AES-GCM for encryption/decryption or HMAC for MAC generation/verification.

| Type | Example | Role |
|---|---|---|
| **DEK – Data Encryption Key** | AES-256 for a record/file/data group | Encrypts application data. |
| **KEK – Key Encryption Key** | Key in KMS to wrap DEKs | Protects other keys; does not necessarily encrypt all data directly. |
| **MAC key** | Key for HMAC-SHA-256 | Authenticates message integrity and origin in a shared-key model. |
| **Session/traffic key** | Session key of a transport protocol | Protects a session or a single direction of data transmission. |
| **KDK – Key Derivation Key** | Input secret to a derivation mechanism | Produces subkeys for separated purposes. |

**AES-256** means the key is 256 bits = 32 bytes. A 32-byte length **does not automatically guarantee** 256 bits of entropy: 32 bytes repeated from a predictable string can still be a weak key.

A system must explicitly document the purpose of each key. Do not use the same byte array for AES, HMAC, token signing, and backup encryption. When multiple related keys are needed, use a standard KDF with **domain separation** (distinct context values per purpose) instead of reusing the raw key.

### 3.2. Asymmetric Key Pairs

Asymmetric cryptography uses a mathematically related **public key** and **private key** pair:

- **Private key:** secret material, which can be used for digital signing or decryption/secret establishment depending on the algorithm.
- **Public key:** distributable; used to verify signatures or perform the corresponding public function.
- **Digital certificate:** helps bind a public key to an identity via a trust mechanism; it does not contain the private key.

Example with digital signatures: an invoice-signing service uses a private key residing inside an HSM/KMS to sign. Recipients use the matching public key to verify. The private key is material requiring absolute secrecy; the public key does not need secrecy yet must be **protected against tampering** and authenticated to the right origin.

**Digital signatures do not encrypt content:** signed documents can remain readable. Separate encryption is required for content confidentiality.

Do not use one key pair for every function: signing keys and secret-exchange keys should be chosen with appropriate algorithms, permissions, and lifecycles.

### 3.3. Shared Secrets and Derived Material

In key exchange protocols such as (EC)DH, parties use private keys and public keys to compute a **shared secret**. The shared secret is typically fed into a **Key Derivation Function (KDF)**, from which session keys or per-direction traffic keys are generated.

```text
Private key A + Public key B
              |
              v
          Shared secret  ------> KDF + salt + context
                                      |
                       +--------------+--------------+
                       v                             v
                  Client key                    Server key
```

A shared secret is secret material and must be handled with a short lifecycle. **ECDH alone does not authenticate the counterparty's identity**: the protocol must include man-in-the-middle defenses, such as signatures/certificates and verifying the right party's public key.

### 3.4. Seeds and Root Material

A **seed** can initialize a cryptographic pseudorandom number generator (CSPRNG/DRBG) or serve as input to a key derivation process. Sensitivity depends on whether keys, generator state, or secret values can be reconstructed from the seed.

- A seed capable of regenerating private keys/mnemonics/derived keys → **extremely sensitive secret**, requiring protection and controlled backup.
- A public salt used with a KDF → **not a secret seed** in the sense above, even though it may also be an input to the derivation function.
- Any random number sequence → not necessarily a key; its **role in the protocol** dictates how it is managed.

Never use timestamps, ordinary random UUIDs, `Math.random()`, or user information to replace a properly designed cryptographic key generator.

## 4. Key-Related Components: Secret, Public, or Integrity-Only?

Several values appear alongside keys yet have different protection requirements.

| Component | Needs Secrecy? | Other Crucial Requirements | Example |
|---|---|---|---|
| AES/HMAC key | **Yes** | Randomness quality, right purpose, validity period. | DEK, MAC key. |
| Asymmetric private key | **Yes** | Prevent unauthorized export, control sign/decrypt operations. | RSA/EC private key. |
| Shared secret/secret seed | **Yes** | Never log, never reuse out of scope, destroy upon expiry. | ECDH secret, root seed. |
| Public key | No | **Authenticity** of key and identity binding. | Public key and certificate. |
| AES-GCM IV/nonce | Usually no | **Must not repeat with the same key**, and right size/format. | 96-bit nonce. |
| KDF salt | Usually no | Matches algorithm, independence/uniqueness when needed. | PBKDF2/Argon2id salt. |
| AAD/encryption context | Usually no | Semantic integrity, bound to exact data/tenant. | `tenantId`, `objectId`. |
| Key ID/alias | Usually no | Permissions to edit/repoint, consistency during rotation. | `orders-prod`. |
| Wrapped DEK | Not necessarily secret like plaintext DEK | Integrity of wrapper, wrap algorithm, root key availability. | DEK under KEK. |
| Ciphertext/tag | Not automatically keying material | Preservation, authentication, replay protection if business logic requires. | AES-GCM ciphertext/tag. |

### Is an IV/Nonce a Secret?

**No.** An AES-GCM IV/nonce is usually stored alongside the ciphertext. What must be guaranteed is **never reusing a nonce with the same key**. If a nonce is reused in GCM, confidentiality and integrity can be severely broken.

A 96-bit random nonce is widely used with GCM, yet systems encrypting at very high rates or reusing DEKs long-term must analyze collision probability and limit ciphertexts per key. Unique counter-based nonce allocation, centralized allocation, or frequent fresh DEK generation may be needed.

### Is a Salt a Secret?

**No.** Salts are usually stored publicly alongside derivation metadata. For example, a password using PBKDF2/Argon2id gets a dedicated salt to hinder lookup attacks and prevent identical inputs from always yielding identical outputs. A salt does not compensate for weak passwords or overly low KDF costs.

### Is AAD/Encryption Context a Key?

**No.** AAD (*Additional Authenticated Data*) is bound to AEAD ciphertext and integrity-checked, yet not encrypted. Some KMSs provide **encryption context** to bind KMS calls to non-secret key-value pairs.

Never place passwords, tokens, personal data, or plaintext DEKs into encryption context: such data can appear in logs or metadata. Also never let a record's tenant ID alone decide access rights; business authorization must be checked from authenticated identities.

## 5. How Is Keying Material Generated and Derived?

### 5.1. Generating New Keys with a Secure Random Source

A new symmetric key should come from a cryptographically secure random number source. In Java, use `KeyGenerator` and the JVM/device provider mechanism for supported algorithms; for high-tier KEKs, prefer KMS/HSM per policy.

```java
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

KeyGenerator generator = KeyGenerator.getInstance("AES");
generator.init(256);
SecretKey dek = generator.generateKey(); // 256-bit AES key
```

Notes:

- `SecretKey` is an object representing a key; whether bytes can be extracted via `getEncoded()` **depends on the provider and key type**.
- Non-exportable keys in KMS/HSM may only be accessible via **handle/ID** and operation-execution APIs.
- **Key length differs from actual entropy**: a 256-bit key derived from a short password can be far weaker than a CSPRNG-generated key.

Never roll your own key by converting a password string to UTF-8 and using it directly as AES bytes; nor assume `SHA-256(password)` is an appropriate derivation mechanism.

### 5.2. Deriving Keys from a High-Entropy Secret: HKDF

**HKDF** (HMAC-based Key Derivation Function) is a standard KDF for extracting and expanding keying material from an input with adequate entropy, such as a key-exchange shared secret.

Conceptual model:

```text
IKM (Input Keying Material) + salt
                 |
          HKDF-Extract
                 |
                PRK
                 |
        HKDF-Expand(info, L)
                 |
           Derived keys
```

- **IKM:** input keying material; must have secrecy/entropy suited to the target usage.
- **Salt:** public value supporting the extract step per HKDF specification; not a password and does not need hiding.
- **PRK:** intermediate *Pseudorandom Key*, **must be protected** as secret keying material.
- **Info:** derivation context, e.g., `orders/encryption/v1` or `orders/mac/v1`, enabling *domain separation*.
- **L:** output key length, depending on the intended algorithm.

Example creating two purpose-separated keys:

```text
k_enc = HKDF(ikm, salt, info="orders/aes-gcm/v1", L=32)
k_mac = HKDF(ikm, salt, info="orders/hmac/v1",    L=32)
```

Two keys derived with different `info` values **should not be used interchangeably**. The snippet above is conceptual notation; real implementations must follow RFC 5869 or standard KDF APIs.

**HKDF does not turn a weak password into high-entropy material.** If the input is a human-memorized password, an appropriate password-handling mechanism is required.

### 5.3. From Passwords to Keys: Do Not Confuse with HKDF

Passwords usually have low entropy and are vulnerable to offline guessing. When an encryption key must be created from a password, choose an appropriate **password-based KDF** such as Argon2id, scrypt, or PBKDF2 with parameters updated for the environment, policy, and compatibility constraints. Use a distinct random salt per instance; weigh CPU/memory cost and protect recoverability.

Separate two distinct goals:

- **Storing passwords for login:** use salted password hashing with appropriate cost; applications do not need to decrypt the original password.
- **Using a password to unlock data:** KDF produces an encryption key, yet if the password is forgotten and no recovery mechanism is designed, data may be undecryptable. Offline password-guessing resistance is especially critical.

For automated backend systems, it is usually better if data keys come from KMS/CSPRNG and applications are authorized via workload identity, rather than tying data security to a human-set password.

### 5.4. Establishing Secrets via Key Agreement

Handshake protocols can use ephemeral asymmetric keys to establish a shared secret, then derive independent traffic keys. Values like ephemeral public keys can travel publicly; ephemeral private keys and shared secrets must be kept secret and discarded when no longer needed.

**Forward secrecy** can be achieved if the protocol properly uses ephemeral key exchange and does not retain session secrets enabling past recovery. Merely having a long-lived RSA/EC key pair or merely "using TLS" is insufficient to infer this property; it depends on version/configuration and the actual handshake.

## 6. Key Hierarchy: Why Are There Often Multiple Key Tiers?

Serious systems generally do not take one root key and use it to encrypt every record. Instead, they organize key tiers by responsibility and scope.

```mermaid
flowchart TD
    R["Root/master key<br/>HSM or trust boundary"] --> K["KEK: orders-prod<br/>managed by KMS"]
    K --> W1["Wrapped DEK A"]
    K --> W2["Wrapped DEK B"]
    W1 --> C1["Order A ciphertext"]
    W2 --> C2["Order B ciphertext"]
```

- **Root/master key:** top-level element; may be held by an HSM and used to protect or establish lower-tier keys per architecture. KMS providers design root tiers differently.
- **KEK:** key used to wrap/unwrap DEKs per KMS policy.
- **DEK:** key encrypting the content of an object or small data scope.
- **Wrapped DEK:** a DEK protected by a KEK and storable alongside ciphertext.

The benefit is separating permissions and limiting blast radius upon key compromise. If one DEK is exposed, data protected by that DEK is at risk; if permission to use a KEK that can open millions of DEKs is compromised, the impact scope is far broader. Manage KMS permissions commensurate with risk.

**Note:** the tree above is a logical example; it does not assert every KMS shares the same internal structure or allows exporting root key material.

## 7. Keying Material in Envelope Encryption

**Envelope encryption** encrypts content with a symmetric DEK and protects the DEK with a KMS-managed KEK. KMS can generate a DEK and return plaintext/wrapped copies through a dedicated API, or support an equivalent unwrap mechanism. Large data is encrypted in the application, avoiding sending all plaintext to KMS.

### 7.1. When Writing Data

```mermaid
sequenceDiagram
    participant App as Orders API
    participant KMS
    participant Store as Storage
    App->>KMS: Request DEK creation with KEK + context
    KMS-->>App: Plaintext DEK + wrapped DEK
    Note over App: Generate fresh nonce; AES-GCM with AAD
    App->>Store: Store ciphertext, nonce, tag, wrapped DEK, metadata
    Note over App: Minimize plaintext DEK retention time
```

**What appears where:**

| Location | Present Material | Requirements |
|---|---|---|
| KMS/HSM | KEK, permissions, policies, key state | Never export KEK when the model forbids it; enforce IAM and auditing. |
| Application memory | Plaintext DEK, in-flight plaintext, nonce, AAD | Retain only while needed; restrict dumps/logs/caches. |
| Database/object storage | Ciphertext, tag, nonce, wrapped DEK, key ID/version | Ensure durability, metadata integrity, and recoverability. |
| Audit logs | Principal, action, key ID, timestamp, outcome | Never log raw DEK, plaintext, or secret context. |

### 7.2. When Reading Data

1. Application authenticates the user and **checks record view permissions** at the business layer.
2. Application reads ciphertext, nonce, wrapped DEK, key identifier, and required metadata.
3. Application calls KMS to unwrap the DEK under an authorized workload identity and exact context.
4. KMS checks policies and returns the plaintext DEK (if API/model permits).
5. Application uses DEK, nonce, and AAD to perform AES-GCM decryption; only accepts plaintext if authentication tag is valid.
6. Application minimizes lifetime of DEK and plaintext in memory and does not write them to logs.

In this flow, a **key reference** may be public, yet **without permission to call `Decrypt` it cannot be used to obtain the plaintext DEK**. Conversely, an attacker who compromises a workload identity with `Decrypt` permission can abuse the API even though the KEK never leaves KMS.

### 7.3. Illustrative Storage Format

```json
{
  "formatVersion": 1,
  "algorithm": "AES-256-GCM",
  "kmsKeyId": "orders-prod",
  "wrappedDek": "<base64-wrapped-dek>",
  "nonce": "<base64-12-byte-nonce>",
  "ciphertextAndTag": "<base64-encrypted-payload>",
  "tenantId": "tenant-42",
  "objectId": "order-1001"
}
```

This is an illustrative structure, not a valid ciphertext. `wrappedDek` is completely different from `dekPlaintext`. Storing the key identifier and metadata helps the system decrypt old data after rotation; identifying fields must be bound with AAD or an appropriate authentication mechanism to prevent swapping data across tenants.

## 8. Java: Example Identifying and Using Keying Material

The Java 17 example below illustrates generating a random AES-256 DEK, creating a unique nonce, and using AAD with AES-GCM. The program **only illustrates a single encryption/decryption within the same process**; it does not include KMS, DEK wrapping, storage, or authorization.

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class KeyingMaterialDemo {
    public static void main(String[] args) throws Exception {
        KeyGenerator keyGenerator = KeyGenerator.getInstance("AES");
        keyGenerator.init(256);
        SecretKey dek = keyGenerator.generateKey(); // secret keying material

        byte[] nonce = new byte[12]; // AES-GCM: typically 96-bit nonce
        new SecureRandom().nextBytes(nonce); // never repeat with same DEK

        byte[] aad = "tenant=42;object=order-1001"
                .getBytes(StandardCharsets.UTF_8); // public yet authenticated
        byte[] plaintext = "Dia chi giao hang"
                .getBytes(StandardCharsets.UTF_8);

        Cipher encoder = Cipher.getInstance("AES/GCM/NoPadding");
        encoder.init(
                Cipher.ENCRYPT_MODE,
                dek,
                new GCMParameterSpec(128, nonce)
        );
        encoder.updateAAD(aad);
        byte[] ciphertextAndTag = encoder.doFinal(plaintext);

        // Illustrates only that nonce and ciphertext may be stored/transmitted.
        System.out.println("nonce = "
                + Base64.getEncoder().encodeToString(nonce));
        System.out.println("ciphertextAndTag = "
                + Base64.getEncoder().encodeToString(ciphertextAndTag));

        Cipher decoder = Cipher.getInstance("AES/GCM/NoPadding");
        decoder.init(
                Cipher.DECRYPT_MODE,
                dek,
                new GCMParameterSpec(128, nonce)
        );
        decoder.updateAAD(aad);
        byte[] recovered = decoder.doFinal(ciphertextAndTag);
        System.out.println("Verified = "
                + Arrays.equals(plaintext, recovered));

        Arrays.fill(plaintext, (byte) 0);
        Arrays.fill(recovered, (byte) 0);
    }
}
```

### Explaining What Is Keying Material

- `dek`: **the actual AES key**; must be kept secret. The `SecretKey` object may hold secret data inside the provider/JVM.
- `nonce`: parameter used for AES-GCM; published with ciphertext yet **must not be reused with the same DEK**. This program encrypts only once with the DEK.
- `aad`: authenticated context, here binding to tenant and object; not encrypted.
- `ciphertextAndTag`: encrypted data and authentication tag returned by Java AES-GCM; does not contain plaintext DEK.
- `getEncoded()`: if used on exportable keys, can return secret bytes; **never print, log, or store arbitrarily**.
- `Arrays.fill`: shortens the lifetime of some plaintext byte arrays, **does not guarantee wiping every copy in the heap, provider, logs, or dumps**; the JVM offers no absolute zeroization guarantee.

To save/read after the process exits, a DEK protection mechanism such as a KMS-wrapped DEK is required. Generating a new DEK on each run as in the example without storing the key safely makes old ciphertexts undecryptable.

### Do Not Do the Following

```java
// Wrong: insecure key generation source and predictable timestamp.
String key = Long.toString(System.currentTimeMillis());

// Wrong: writing secret bytes to logs (if provider allows export).
// System.out.println(Arrays.toString(dek.getEncoded()));

// Wrong: reusing the same nonce and same DEK for multiple AES-GCM ciphertexts.
// encrypt(dek, sameNonce, messageA);
// encrypt(dek, sameNonce, messageB);
```

In real applications, KMS/HSM handles root key governance, while Java only uses material granted under proper permissions and scope. Cryptographic libraries/providers still must be configured correctly.

## 9. States and Lifecycle of Keying Material

To understand why "key management" is more than "key storage," trace a DEK/KEK through its key states:

| Phase | Where Does Key Material Appear? | Controls |
|---|---|---|
| **Generation** | CSPRNG/KMS/HSM or approved provider | Entropy, algorithm, length, purpose, and owner. |
| **Provisioning** | KMS API, authenticated distribution channel | Workload identity, TLS/transport, restricted issuance permissions. |
| **Storage** | KMS/HSM, key store, wrapped DEK | Encryption, storage protection, permissions, integrity, and backups. |
| **Use** | HSM or process memory | Only permitted operations; avoid copies, logs, dumps, long caches. |
| **Rotation** | Old and new key versions may coexist | Exact version on decrypt; rewrap/re-encrypt per plan. |
| **Disable/Revoke** | Material may still exist while usage permissions are blocked | Check DEK caches, active sessions, and previously issued copies. |
| **Destroy** | Delete material via verified mechanism | Prevent unauthorized recovery; cross-check backups and data still needing reads. |

### 9.1. Does "Rotating the KEK" Rotate the DEK?

**Not automatically.** Suppose DEK-A encrypts a file, while KEK-v1 wraps DEK-A.

```text
Before rotation:
File ciphertext = AES-GCM(DEK-A, file)
Wrapped DEK-A  = Wrap(KEK-v1, DEK-A)

After switching to KEK-v2 and rewrapping:
File ciphertext = unchanged
Wrapped DEK-A  = Wrap(KEK-v2, DEK-A)

If DEK-A was compromised:
Must generate DEK-B, re-encrypt file with DEK-B and a fresh nonce.
```

Rewrap changes only the **DEK protection layer**, not the DEK or data ciphertext. If the old DEK was compromised, **re-encrypting the data** under a new DEK is required. If the old KEK is deleted before rewrapping or before KMS can use the old version to decrypt, data may lose recoverability.

### 9.2. Revoking Permissions and Deleting Keys Differ

- **Revoke access:** denies new KMS operations for an identity; does not retrieve plaintext DEKs issued earlier.
- **Disable key:** causes the service to stop accepting operations based on key state; DEKs remaining in application memory may still work.
- **Destroy key:** destroys key material per workflow; if no recovery copy remains, dependent data may become unreadable.
- **Cryptographic erasure:** effective only when **every copy of the material needed to decrypt** is genuinely unusable. Deleting a key ID or changing an alias is insufficient.

Before destroying, review retained data, backups, DR systems, imported external keys (BYOK), and retention obligations.

## 10. At Which Layers Do KMS and HSM Protect Keying Material?

### KMS – Key Management Service

KMS typically provides APIs for creating/declaring keys, using keys, generating DEKs, wrap/unwrap, policies, states, rotation, and auditing. API names and supported key types vary across platforms. Some APIs intentionally return plaintext DEKs; those APIs require highly sensitive permissions, even though the KEK stays inside KMS.

### HSM – Hardware Security Module

HSMs protect and execute operations with keys inside the device's security boundary per specific capabilities/configurations. A signing private key can be **non-exportable**: applications send the appropriate message/digest and receive a signature, without obtaining the raw private key. KMS may rely on an HSM to protect root keys.

### Secrets Manager and PKI

- **Secrets managers** suit managing application passwords, API tokens, connection strings, and sometimes sensitive keys. However, they do not automatically replace KMS/HSM cryptographic material lifecycle management.
- **PKI/CA** manages certificates and public key trust relationships. A digital certificate is public metadata/an object, while the corresponding private key must be protected in KMS/HSM or a suitable trust boundary.

**Distinguish "storing the key" from "being allowed to use the key":** a service without raw KEKs that still has permission to call KMS `Decrypt` on all DEKs can cause a severe incident. Usage authorization is itself part of protecting keying material.

## 11. Access Control and Auditing of Keying Material

### 11.1. Least Privilege for Each Role

| Role | Needed Permissions | Should Not Grant by Default |
|---|---|---|
| Order write service | Generate DEK/encrypt under order KEK | Edit policies, delete keys, decrypt other domains' data. |
| Order read service | Unwrap/decrypt DEK within permitted order scope | Key admin permissions and read rights across all tenants. |
| Key administrator | Create, adjust policies, rotate per workflow | Permission to read business plaintext if unneeded. |
| Auditor | View metadata, policies, audit logs | Decrypt, export keys, or modify logs. |
| Emergency break-glass account | Time-bounded, approved, monitored permissions | Long-lived uncontrolled permissions. |

Authorization mechanisms can include IAM roles, resource policies, grants, and conditions on encryption context, environment, and deployment region. **Tenant checking at the application layer remains mandatory**, even when KMS also supports context binding.

### 11.2. Auditing Without Exposing Keying Material

Log `who`, `when`, `keyId`, `operation`, outcome, environment, and request/correlation ID. Examples worth monitoring:

- Many `Decrypt` calls from unfamiliar workloads or off-hours.
- Unexpected policy/grant modifications.
- Keys disabled or scheduled for deletion.
- Consecutive failures due to wrong context or permissions.
- Sudden spikes in `GenerateDataKey` or `Sign` volume.

**Never log plaintext DEKs, private keys, shared secrets, seeds, tokens, plaintext, or sensitive data embedded in encryption context**. Audit logs must have tamper/unauthorized-deletion protection and retention policies.

## 12. Typical Mistakes When Managing Keying Material

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Committing raw DEK/private key into Git or container images. | Long-term key exposure; hard to track all copies. | KMS/HSM, runtime identity, rotate if exposed. |
| Thinking Base64 is encryption. | Key bytes are trivially recovered. | Base64 is only encoding; use real wrapping/encryption. |
| Arbitrarily deriving an AES key with `SHA-256(password)`. | Vulnerable to offline password-guessing attacks. | Appropriate password KDF, salt, and adequate cost parameters. |
| Reusing AES-GCM nonces with the same DEK. | Can break confidentiality and integrity. | Unique nonce rules and scoped DEK usage limits. |
| Granting every app `Decrypt` on every KEK. | One compromised identity impacts multiple data domains. | Least privilege and environment/data isolation. |
| Believing public keys must stay secret while failing to authenticate origin. | Focusing on the wrong property; vulnerable to public key substitution. | Protect authenticity and trust chain of public keys. |
| Saving wrapped DEKs while losing key ID/version. | Hard to select the right KEK/version to decrypt old data. | Ciphertext format with consistent, authenticated metadata. |
| Deleting old KEK right upon rotating an alias. | Old data cannot be unwrapped. | Phased rewrap, test before destruction. |
| Disabling KEK and believing nobody can read old data. | Plaintext DEKs may remain in cache/memory. | Manage caches, TTLs, revoke sessions, and runtime controls. |
| Backing up ciphertexts without ensuring key recovery paths. | Backups exist yet cannot be decrypted. | End-to-end recovery covering keys/versions and permissions. |
| Logging all debug parameters, including key bytes. | Logs become a data leakage source. | Redact, restrict log access, and audit minimal metadata. |

## 13. Material Classification Example in a Signing and Encryption System

An e-invoicing platform performs two functions:

1. Encrypts customer addresses/phone numbers using AES-GCM and envelope encryption.
2. Signs documents using the organization's private key housed in an HSM.

Classification table:

| Value | Role | Holding System | Policy |
|---|---|---|---|
| KEK `invoice-prod` | Key protecting DEKs | KMS | Only roles authorized to wrap/unwrap. |
| DEK of invoice #123 | Dedicated AES key for record | App RAM during processing, wrapped DEK in DB | Never log, minimize time in plaintext. |
| AES-GCM nonce | Encryption parameter | Database next to ciphertext | Never repeat with same DEK. |
| Wrapped DEK | Protected DEK | Database | Bind proper key ID/metadata and integrity checks. |
| HSM signing private key | Invoice-signing private key | HSM | Non-exportable; only signing service can call `Sign`. |
| Public signing key/certificate | Signature verification | Recipients and public store | Authenticate source/certificate, track expiry and revocation. |
| Document hash/digest | Input/auxiliary signing data | Signing service | Appropriate algorithm; ensure exact signed content accuracy. |
| IAM role and KMS key ID | Identity/permission and reference | Infrastructure/application | Least privilege; prevent unauthorized policy edits. |

If the database is exposed while KMS/HSM permissions and plaintext remain safe, an attacker does not automatically gain the DEK or signing private key. If the signing server is compromised, the attacker can request **valid signatures** within the granted role scope; the HSM does not evaluate whether business content should be signed. Hence business validation, rate limits, anomalous signing monitoring, and high-risk approval workflows are needed.

## 14. Design Checklist and Self-Check Questions

### Pre-Production Checklist

- [ ] Listed every type of keying material and classified it: plaintext secret, wrapped/protected, public, or metadata.
- [ ] Defined purpose/algorithm/length/entropy source for each key.
- [ ] Never shared the same keying material across different purposes.
- [ ] Generated nonces/IVs per algorithm spec and guaranteed uniqueness where needed.
- [ ] Used proper KDFs: HKDF for high-entropy secret inputs; password KDFs for passwords.
- [ ] Stored secret material in KMS/HSM or under vetted protection, restricting key export.
- [ ] Defined permissions by workload, key, operation, environment; also checked business authorization.
- [ ] Designed envelope encryption with wrapped DEK, key ID, algorithm, IV, and tag.
- [ ] Prepared plans for rotation, rewrap/re-encrypt, disable/revoke, and cache handling.
- [ ] Audited key operations without logging raw secret keying material.
- [ ] Tested backup/DR capability to decrypt old data with exact key versions.
- [ ] Prepared incident response for DEK exposure, decrypt identity compromise, or unauthorized signing key use.

### Self-Check

**Question 1.** A database contains `ciphertext`, `nonce`, `wrappedDek`, and `kmsKeyId`. Why can it still remain safe if the database is read without authorization?

**Hint:** because there is no **plaintext DEK** or permission to unwrap via KMS; yet it still depends on algorithm, policy, metadata integrity, and protection of systems handling plaintext.

**Question 2.** Why does a public key not need secrecy yet still require strict management?

**Hint:** must authenticate the key belongs to the right subject; a fake public key can divert signature verification, encryption, or key exchange to an attacker.

**Question 3.** KEK rotation succeeded; is it necessary to re-encrypt all files with new DEKs?

**Hint:** not automatically; if DEKs remain safe, you may only need to **rewrap DEKs** and keep ciphertexts. If a DEK was compromised, re-encrypting data under a new DEK is required.

**Question 4.** Salt, nonce, and AAD can all be public; can they be used interchangeably?

**Hint:** no. Salt supports KDFs, nonce satisfies specific encryption operation rules, and AAD is authenticated context. Each value has different rules and purposes.

## 15. Remember

**Keying material** is the central concept for understanding what actually requires protection in cryptographic systems: raw secret keys, private keys, seeds, and shared secrets need secrecy; wrapped DEKs must be paired with proper protection mechanisms; public keys need origin authentication; nonces/IVs/salts/AADs have specific technical requirements and usually do not need secrecy.

Secure KMS/HSM design begins with **accurate classification of material**, then ties each type to usage permissions, scope, storage location, validity period, rotation, auditing, and recoverability. Strong encryption only matters when keying material is generated and managed properly throughout its lifecycle.

### Professional References

- **NIST SP 800-57 Part 1**, *Recommendation for Key Management*: key roles, lifecycle, and protection.
- **NIST SP 800-133 Rev. 2**, *Recommendation for Cryptographic Key Generation*: principles of cryptographic key generation.
- **NIST SP 800-56C Rev. 2**, *Recommendation for Key-Derivation Methods in Key-Establishment Schemes*: key derivation in key-establishment schemes.
- **NIST SP 800-38D**, *Recommendation for Block Cipher Modes of Operation: Galois/Counter Mode (GCM) and GMAC*: IV, uniqueness, and GCM authentication.
- **RFC 5869**, *HMAC-based Extract-and-Expand Key Derivation Function (HKDF)*: IKM, salt, PRK, and info.
- **OWASP Key Management Cheat Sheet**: principles for managing and protecting keys in applications.
