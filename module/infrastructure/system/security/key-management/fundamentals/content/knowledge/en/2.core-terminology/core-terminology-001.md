# Key (Cryptographic Key)

## 1. What Is a Key?

A **key (cryptographic key)** is a value used by a cryptographic algorithm to perform an operation such as encryption, decryption, digital signing, signature verification, or deriving a shared secret. The algorithm is typically public; security depends on a properly designed algorithm, a sufficiently strong key, and how the key is managed.

For example, in a system storing customer records:

- Data is encrypted using AES-GCM with a **symmetric secret key**. Anyone authorized to decrypt needs that exact key.
- A service signs a message with a **private key**; the recipient uses the corresponding **public key** to verify the signature.
- A Key Management System (KMS) or Hardware Security Module (HSM) can hold the root key and allow applications to use the key through authorized operations, limiting exposure of the key material.

A key is not synonymous with a password, digital certificate, key identifier, or encryption algorithm. These concepts are related, but they have different functions and risks.

> **Core principle:** Protection of encrypted data fails if an attacker obtains the corresponding decryption key, or gains permission to ask a service to decrypt on their behalf. Therefore, key security encompasses both protecting the key value **and** controlling permission to use the key.

## 2. Attributes to Understand About a Key

| Attribute | Meaning | Example |
|---|---|---|
| Key material | The actual bits used in cryptographic operations; may be secret or public depending on key type | 256 randomly generated bits for AES-256 |
| Algorithm | Specifies how the key is used | AES-256-GCM, Ed25519, RSA-OAEP |
| Key usage | Operations permitted to be performed | Encrypt/decrypt, sign/verify, wrap/unwrap |
| Key ID | Name or reference to locate the key | ID of the key in KMS |
| Key version | Distinguishes key material before and after rotation | v1, v2 |
| State | Whether the key is still in use or has been disabled, revoked, or destroyed | Active, disabled, pending deletion |
| Managing principal and access permissions | Who can create, use, rotate, view metadata, or destroy the key | Payment service only has decrypt permission for one scope |

**Key ID/alias is not key material**: knowing a key's name does not automatically grant permission to perform operations with the key. Conversely, merely hiding the Key ID is not a key protection measure either.

Key length and security level are two concepts that must be distinguished:

- AES-128 uses a 128-bit key; AES-256 uses a 256-bit key. This length refers to the key space of the symmetric algorithm and does not guarantee that the entire system achieves a corresponding security level if a nonce is reused, the key is exposed, or access permissions are misconfigured.
- A 3072-bit RSA key cannot be compared directly to a 256-bit AES key. Key sizes across different algorithm families do not represent the same security strength.
- A key must be generated using a **Cryptographically Secure Pseudorandom Number Generator (CSPRNG)** or an appropriate key derivation process. A predictable string, even if long, is still a weak key.

## 3. Classification of Keys by Usage

| Key Type | Who Needs to Keep It Secret? | Typical Role | Notes |
|---|---|---|---|
| **Symmetric key** | Every party authorized to encrypt/decrypt | AES-GCM protecting records, files, stored data | The same key serves both encryption and decryption; hard to distribute securely among many parties |
| **Public key** | Does not need to be secret, but its true owner must be authenticated | Encrypting to a recipient, verifying signatures, key exchange | Being public does not mean any key sent can be trusted |
| **Private key** | The owner or key-protection system | Decrypting in an appropriate scheme; digital signing; participating in key agreement | Private key compromise can lead to forgery or loss of confidentiality depending on function |
| **Data Encryption Key (DEK)** | Only the component that needs to process data | Encrypting actual data, typically with AES-GCM | Can be a dedicated key per object, file, session, or data group |
| **Key Encryption Key (KEK)** | Authorized key management service/process | Encrypting or wrapping a DEK | Should have a separate permission scope and lifecycle from the DEK |
| **Root/master key** | Key management trust domain | Protecting subordinate keys | Naming depends on the system; being called a master key does not automatically mean exportable key material |

An **asymmetric key pair** consists of a mathematically related public key and private key. Not every key pair supports every operation:

- **Ed25519** is typically used for digital signatures; do not use an Ed25519 key pair to encrypt data with AES or RSA.
- **X25519** is typically used in key agreement: combining one party's private key and the other party's public key to compute a shared secret, then using an appropriate KDF to derive keys for the protocol.
- **RSA-OAEP** is an asymmetric encryption scheme; **RSA-PSS** is a digital signature scheme. Do not equate the two purposes simply because both involve RSA.

A key pair can be described by its algorithm, purpose, owner identity, access policy, and validity period. Metadata aids governance; the private key material itself must still be protected separately.

## 4. How Is a Key Different from Easily Confused Terms?

| Term | How Is It Different from a Key? | Consequences of Confusion |
|---|---|---|
| **Password/passphrase** | A user-chosen secret, usually with lower entropy than a randomly generated key | Using a password directly as an AES key makes the key easy to guess |
| **Salt** | A typically public value used in password derivation functions to prevent shared outputs and help resist lookup tables | Keeping a salt secret does not replace choosing an appropriate KDF |
| **IV/nonce** | An auxiliary value that must satisfy specific encryption mode requirements; for AES-GCM, the nonce must be **unique for the same key** | Reusing a nonce with the same GCM key can leak information and break authenticity |
| **AAD** (Additional Authenticated Data) | Unencrypted data whose integrity is verified in AEAD | Failing to verify AAD properly can cause record or tenant scope confusion |
| **Digital certificate** | A certificate binding a public key to an identity through a trust/signature mechanism | Accepting an unauthenticated public key can lead to key substitution attacks |
| **Key ID / alias** | A reference to a key, not the key itself | Seeing an ID does not mean possessing decryption rights |
| **Access token** | API access authorization credential; it may be signed by a key, but the token itself is not a signing key | Token leakage and signing key leakage require different incident response plans |

When a key needs to be derived from a password, use an appropriate **password-based KDF** such as Argon2id, scrypt, or PBKDF2 configured for the context, with a unique salt and sufficiently resource-intensive parameters. When you already have a high-quality cryptographic secret and need to derive multiple purpose-specific keys, use a KDF such as HKDF with context separation. Do not hash a password once and treat the result as a strong key.

## 5. How Do Keys Participate in Operations?

### 5.1. Symmetric Encryption and Integrity

With **AES-GCM** (an Authenticated Encryption with Associated Data mode, AEAD), inputs typically include a secret key, a nonce, and plaintext; AAD may also be provided. Outputs consist of ciphertext and an authentication tag.

~~~text
AES-GCM.encrypt(key, nonce, plaintext, aad)
    -> ciphertext + authentication_tag

AES-GCM.decrypt(key, nonce, ciphertext, tag, aad)
    -> plaintext, or authentication error
~~~

To decrypt successfully, the recipient must have the exact key, nonce, tag, and AAD. **The nonce is usually stored alongside the ciphertext and does not need to be kept secret**, but it must adhere to the uniqueness rule for the same key. A 96-bit nonce and 128-bit tag are a common AES-GCM configuration; choose a nonce generation strategy and limit the number of ciphertexts per key according to system design to avoid collisions. Do not reuse a nonce with the same key even when the plaintext differs.

### 5.2. Asymmetric Encryption

In an appropriate asymmetric encryption scheme, the sender uses the **recipient's public key** to encrypt a small piece of data or a session key; the recipient uses their **private key** to decrypt. Real-world systems typically combine asymmetric and symmetric encryption to handle large data more efficiently.

An easily overlooked point is the **authenticity of the public key**: you must verify that the public key genuinely belongs to the recipient (via certificate, PKI, authenticated channel, or another trust mechanism). Otherwise, an attacker can substitute their own public key.

### 5.3. Digital Signatures

~~~text
signature = Sign(private_key, message)
valid     = Verify(public_key, message, signature)
~~~

Digital signatures verify integrity and origin according to the key's trust model; they **do not encrypt the content to preserve confidentiality**. Signing keys must be strictly protected because anyone who obtains the private key can forge signatures. When a signing key compromise is detected, trust must be revoked, the key replaced, verifiers updated, and previously issued signatures evaluated.

### 5.4. Key Agreement and Key Derivation

In protocols such as (EC)DH, two parties contribute their private keys and exchange public keys to compute a shared secret. That secret is typically passed through a **KDF**, combined with protocol context, to produce appropriate session keys. Intermediate output bytes should not be used directly as application keys when the protocol requires derivation.

## 6. Lifecycle of a Key

Effective key management begins before a key is used and ends only when no copies or unauthorized usage capabilities remain.

~~~mermaid
flowchart LR
    A["Generate or derive key"] --> B["Provision and activate"]
    B --> C["Use and monitor"]
    C --> D["Rotate / replace key"]
    D --> E["Stop using for new data"]
    E --> F["Revoke / disable"]
    F --> G["Destroy per retention policy"]
    D --> C
~~~

| Phase | Actions to Take | Questions to Answer |
|---|---|---|
| Generation | Generate the key using a CSPRNG/HSM or derive with an appropriate KDF; assign purpose and algorithm | Is the key strong enough and generated in a trusted environment? |
| Distribution/provisioning | Deliver the key or key usage permission over a secure, authenticated channel | Can anyone other than authorized principals receive the key? |
| Storage | Keep the key in a KMS/HSM, secret store, or appropriate protection mechanism; limit copies | Does the key appear in configs, logs, backups, or repositories? |
| Usage | Enforce operation-level permissions, authenticate calling services, restrict usage scope, log audit events | Who is allowed to call decrypt, sign, unwrap? |
| Rotation | Create a new version, switch new creation tasks to that version, plan handling for old data | Which version will decrypt old ciphertexts? |
| Revocation/disablement | Block key usage upon compromise, personnel changes, permission changes, or policy updates | Are there secondary grant paths, caches, or uncontrolled copies? |
| Retention/destruction | Retain old keys for as long as needed to decrypt valid data; perform controlled destruction when no longer needed | How are backups, replicas, and long-term archived data handled? |

**Rotation ≠ revocation ≠ destruction:**

- **Rotation**: starting to use new key material per policy or after an incident. Old versions may still be needed to read historical data.
- **Revocation/disablement**: preventing a key from continuing to be used. For distributed public keys, signature/certificate verifiers must be updated; merely disabling in an internal store may not prevent external parties from continuing to trust the key.
- **Destruction**: rendering key material unusable. If data exists only as ciphertext dependent on a destroyed key, that data may be permanently lost. Destroying keys for cryptographic erasure is only reliable after evaluating copies, caches, backups, and places where plaintext is still held.

Each key requires a **cryptoperiod** (a defined usage time span) suited to its purpose, risk, and operational requirements. There is no single rotation interval right for every key type.

## 7. Keys in KMS, HSM, and Envelope Encryption Architectures

A **KMS (Key Management Service/System)** manages key lifecycle and usage policies, typically providing APIs, IAM, auditing, rotation, and application integration. An **HSM (Hardware Security Module)** provides a hardware environment designed to protect keys and execute cryptographic operations; a KMS may use an HSM underneath. Not every key in a KMS is allowed to have its raw material exported.

**Envelope encryption** uses a key hierarchy to encrypt data at scale:

1. An authorized application asks KMS to generate a DEK or generates a DEK using an appropriate random source. In the KMS GenerateDataKey model, the service may return a temporary **plaintext DEK** along with an **encrypted DEK** under a managed key.
2. The application uses the plaintext DEK to encrypt data locally with AEAD, such as AES-GCM.
3. The application stores **ciphertext + nonce + tag + encrypted DEK + key ID/version + necessary metadata**. The plaintext DEK resides in memory only for as long as needed; do not store or log it.
4. When reading, an authorized service calls KMS to decrypt/unwrap the encrypted DEK, then uses the recovered DEK to decrypt the data and verify the tag/AAD.

~~~mermaid
flowchart TB
    K["KMS / Protected KEK"] -->|"Generate or wrap DEK"| W["Encrypted DEK"]
    D["Temporary DEK in memory"] -->|"AES-GCM"| C["Encrypted data + nonce + tag"]
    K -.->|"Issue temporary DEK per permission"| D
    W --> S["Data store"]
    C --> S
~~~

For example, a record in an object store might save:

~~~yaml
keyId: kms-key-for-customer-records
keyVersion: v3
encryptedDataKey: "<base64 of wrapped DEK>"
nonce: "<base64 AES-GCM nonce>"
ciphertextWithTag: "<base64 ciphertext and tag>"
algorithm: AES-256-GCM
~~~

This is **illustrative metadata**, not a universal standard format across all KMSs. Real-world systems must properly bind the key ID, purpose, tenant, and encryption context; with AEAD, critical identifying fields can be included in AAD to prevent swapping data across contexts.

**Rotating a KEK does not necessarily require re-encrypting all data**: in a suitable architecture, DEKs protected by the old KEK can be unwrapped and re-wrapped under the new KEK (rewrap), while data ciphertexts remain unchanged. **Replacing a DEK** typically requires decrypting the data with the old DEK and re-encrypting it with the new DEK. If the KMS provider retains old key versions for decryption, you must check the specific service's policies and version management behavior.

An HSM/KMS does not replace access control design: a service with broad decrypt permissions that gets compromised or abused can still expose plaintext even though the key material never leaves the HSM.

## 8. Java Example: Creating and Using an AES-GCM Key

The following example illustrates **symmetric key generation and authenticated encryption in a single run** using the Java Cryptography Architecture (JCA). The key exists only in memory; this is an educational example, **not** a persistent key storage solution for real-world applications.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class KeyExample {
    public static void main(String[] args) throws Exception {
        // Generate 256 key bits from a cryptographically suitable random source.
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey dek = generator.generateKey();

        // GCM requires a unique nonce for the same key.
        byte[] nonce = new byte[12]; // 96 bits
        new SecureRandom().nextBytes(nonce);

        byte[] aad = "tenant=42;record=17".getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "Du lieu can bao ve".getBytes(StandardCharsets.UTF_8);

        Cipher encryptor = Cipher.getInstance("AES/GCM/NoPadding");
        encryptor.init(Cipher.ENCRYPT_MODE, dek, new GCMParameterSpec(128, nonce));
        encryptor.updateAAD(aad);
        byte[] ciphertextWithTag = encryptor.doFinal(plaintext);

        // When reading back, must provide the exact key, nonce, and AAD.
        Cipher decryptor = Cipher.getInstance("AES/GCM/NoPadding");
        decryptor.init(Cipher.DECRYPT_MODE, dek, new GCMParameterSpec(128, nonce));
        decryptor.updateAAD(aad);
        byte[] recovered = decryptor.doFinal(ciphertextWithTag);

        if (!Arrays.equals(plaintext, recovered)) {
            throw new IllegalStateException("Decryption mismatch");
        }
        System.out.println("AES-GCM round-trip OK");
    }
}
~~~

Key takeaways from the code snippet:

- The **key** is the `dek` variable of type `SecretKey`; nonce, AAD, and ciphertext are separate components.
- The recipient must use the exact **same key** to decrypt AES-GCM. Changing the key, nonce, AAD, or modifying the ciphertext/tag normally causes decryption to fail with an authentication error.
- The ciphertext must be stored with the nonce and tag (in JCA, the `doFinal` output typically contains the ciphertext combined with the tag). Do not store plaintext `dek` alongside ciphertext in production systems.
- When encrypting multiple messages with the same key, there must be a strategy ensuring unique nonces and appropriate operational limits; 96-bit random generation has a collision probability that increases with usage count, so it should not be treated as an absolute guarantee at all scales.
- In production deployments, applications need KMS/HSM or an equivalent key management mechanism, authorization, version management, a recovery plan, and clearing sensitive data from memory within technical limits.

## 9. Designing Access Control and Auditing Around Keys

Keys are typically protected via **operation permissions** rather than allowing every application to read raw bytes. A good policy should specify:

- **Who** can call: authenticated workload/service identities, humans, or roles, without sharing one administrative account across all applications.
- **What they can do**: distinguish between create, encrypt, decrypt, sign, verify, rotate, disable, schedule deletion, and policy administration. Someone allowed to use a key is not automatically allowed to change its policy or delete it.
- **Which key and in what context**: keys intended for production must not be arbitrarily shared with test environments; separate tenants, applications, and purposes according to risk needs.
- **How to audit**: log KMS/HSM activity including caller identity, operation, key ID, timestamp, outcome, and permitted context; do not log private keys, plaintext DEKs, passwords, or sensitive plaintext.

**Least privilege** policies, separation of duties between key administration and key usage, anomalous operation alerts, rate limiting, and periodic permission reviews are all important. Encryption/decryption logs can contain sensitive metadata, so the audit system itself also requires access controls and appropriate retention periods.

## 10. Risks of Mismanaging Keys

| Mistake | Consequence | Prevention |
|---|---|---|
| Hard-coding keys in source code, config files, or images | Anyone who can read the repository, artifact, or backup can obtain the key | Grant key usage permissions via KMS/secret store; scan for and remediate leaked secrets |
| Logging or transmitting plaintext DEKs/private keys unnecessarily | Opens extra leakage paths outside the primary protection boundary | Restrict key export, use TLS, block logging, and clear temporary copies |
| Reusing a nonce with the same AES-GCM key | Can break confidentiality and authenticity of the data | Design unique nonces per encryption operation for each key |
| Using one key for multiple tenants or unrelated purposes | An incident in one scope spreads to other scopes | Separate keys, policies, and derivation contexts |
| Changing only the Key ID while keeping the same key material | Does not resolve key material compromise | Verify rotation actually creates new material/versions |
| Destroying old keys before migrating data | Cannot read old ciphertexts, causing data loss | Inventory data, rewrap/re-encrypt, rehearse recovery before destruction |
| Having no revocation process for compromised keys | Attackers continue to decrypt or forge signatures | Disable, replace keys, distribute revocation info, and investigate |
| Trusting unauthenticated public keys | May encrypt to the wrong party or verify signatures for the wrong subject | Authenticate certificates/keys and bind identities |
| KMS granting overly broad decrypt permissions | An attacker with application access can request bulk decryption | Limit scope and permissions, monitor anomalies, separate duties |
| Losing key backups or keeping uncontrolled copies | Data loss or persistence of keys thought to be destroyed | Protected backups, tested recovery, and management of all copies |

When a key is suspected of compromise, merely creating a new key is not enough. You must identify which data/signatures are affected, block continued usage of the old key, migrate data or verification, handle caches/copies, and monitor for signs of abuse. Urgency depends on key type: losing a signing private key carries a forgery risk different from losing a data-encrypting DEK.

## 11. Design Example: Multi-Tenant Customer Record Storage System

Suppose an application stores millions of records belonging to multiple tenants:

1. Each record or group of records has a DEK generated by a CSPRNG, following the chosen isolation boundary; the application uses AES-GCM to encrypt.
2. The DEK is protected by KMS using a KEK, while ciphertext, nonce, tag, encrypted DEK, and version are stored in the data store.
3. A service identity is only permitted to use the DEK unwrapping operations needed for its tenant and environment; decryption requests are tied to record access permission checks.
4. Tenant ID and record ID are bound using AAD or an authenticated encryption context to restrict ciphertext swapping between records.
5. Key usage events are audited. When rotating the KEK, the system supports rewrapping DEKs and preserving access to old data as planned; when a DEK is compromised, the system evaluates the relevant set of records for re-encryption.

This design shows that **a key is not an isolated secret string**. A key is an asset bound to an algorithm, purpose, identity, version, access permissions, and lifecycle.

## 12. Self-Check

**Question 1.** AES-GCM ciphertext is accompanied by a nonce. Does the nonce need to be kept secret like the key?

**Answer:** The nonce does not necessarily need to be kept secret. What is mandatory is never repeating a nonce with the same key and ensuring the integrity/structure of related data.

**Question 2.** Does rotating a KEK always require re-encrypting all original data?

**Answer:** No. With proper envelope encryption, DEKs can be rewrapped under the new KEK; replacing a DEK usually requires re-encrypting the data.

**Question 3.** If a private key resides in an HSM, is the application guaranteed not to leak plaintext?

**Answer:** No. An application with decrypt or sign permissions can still be abused. Operations must still be restricted, callers authenticated, and actions audited.

**Question 4.** Is renaming a key from v1 to v2 considered rotation?

**Answer:** Not if it is only a label change. Rotation requires replacing the key material or cryptographic version via an actual mechanism and a corresponding transition plan.

**Question 5.** Does a digital signature make a message confidential?

**Answer:** No. Digital signatures support authentication and integrity; content confidentiality requires an appropriate encryption mechanism.

**Remember:** Whenever you encounter the term **key**, ask: what type of key is this, what operation is it used for, who has permission to use it, where does the key material reside, what is the current version, and what happens when the key is compromised, expired, or destroyed? That is the foundation for connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, authorization, and auditing in a secure key management system.
