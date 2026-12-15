# Key Material and Key Metadata

In an encrypted system, answering "where is the key?" only solves half the problem. The system also needs to know **which key it is, what purpose it serves, which version is active, who is allowed to use it, and when it must be retired**. The actual secret or cryptographic value is called **key material**; the information that describes and governs key management is called **key metadata**.

These are two foundational concepts of **key management**. Understanding the boundary between them helps design proper processes for generating, provisioning, storing, using, rotating, revoking, and destroying keys; while connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Identify key material, even when key material is encrypted or referenced only through a KMS/HSM.
2. Classify key metadata and distinguish **key** metadata from **per-encryption** metadata.
3. Describe how keys and metadata work together in data encryption, digital signatures, rotation, and revocation.
4. Design storage structures and access controls that reduce key leakage, wrong key version selection, or metadata tampering.

## 2. What Is Key Material?

**Key material** consists of the cryptographic values used directly as, or used to generate, a key for cryptographic operations. Depending on the algorithm, this can be the byte sequence of a symmetric key, private key components, public key components, a key-generation seed, or key shares in a secret-sharing scheme.

Not all key material needs to be kept secret:

| Type | Example | Primary Protection Requirement |
|---|---|---|
| **Symmetric key** | AES-256 key encrypting data (DEK); HMAC key | Keep secret, prevent unauthorized modification, limit places where plaintext exists |
| **Asymmetric private key** | RSA, EC, or Ed25519 private key for decryption/signing | Keep secret, prevent unauthorized use, prefer operations inside KMS/HSM |
| **Asymmetric public key** | RSA/EC public key for encryption or signature verification | Does not require secrecy, but **provenance and integrity** must be authenticated |
| **Key-generation material** | Secret seed, KDF root key, key share | Protect according to sensitivity; exposing a seed can compromise many derived keys |
| **Wrapped key** | DEK encrypted under a KEK (wrapped DEK) | Still **key material in protected form**, not "just metadata" |

For example, an AES-256 key has 256 bits (32 bytes) of key value. A name string like **customer-data-key** is not those 32 bytes; it is merely a name/identifier pointing to the key. Likewise, a KMS path and an HSM object ID are **references** to key material, not plaintext key material.

### 2.1. DEK, KEK, and the Principle of Separation of Duties

- **Data Encryption Key (DEK):** the key that performs encryption/decryption of application data; typically uses a symmetric algorithm like AES-GCM.
- **Key Encryption Key (KEK):** the key used to protect (wrap/unwrap) DEKs or other keys. Many designs keep KEKs inside KMS/HSM and never export them in plaintext.
- **Signing key:** a private key used to generate digital signatures; usually has a different purpose and policy from an encryption key.

A single key should not be used for multiple unrelated functions simply because the key length matches. A "one key per purpose" policy limits impact when a service or key is compromised.

### 2.2. Things Commonly Mistaken for Key Material

A **salt** used for a key derivation function is usually not secret and is not itself a key. A **nonce/IV** is an encryption-operation parameter, also not a key; with AES-GCM, nonces must be **unique under the same key**. An **authentication tag** verifies ciphertext integrity, not a key. A **digital certificate** is a structure containing a public key and identity-binding information signed by an issuer; the corresponding private key is not inside the certificate.

Passwords, API tokens, and access tokens are all secrets that may require strict protection, but they are not automatically considered cryptographic keys under the definition above. Avoid applying the wrong engineering workflow just because everything is generically called a "secret".

## 3. What Is Key Metadata?

**Key metadata** is the information that describes, identifies, classifies, and controls how the system manages/uses a key. It does not replace cryptographic operations, but it determines whether the system selects the **right key** and enforces the **right policy**.

| Metadata Group | Illustrative Fields | Meaning |
|---|---|---|
| Identification | **keyId**, **keyVersion**, alias | Identifies a specific key/version; an alias may point to different versions over time |
| Cryptographic attributes | **algorithm**, **keySize**, key type, purpose | Distinguishes AES, RSA, EC; used for encryption, MAC, signing, or wrapping |
| Origin and storage | origin, KMS/HSM reference, provider, region, **exportable** | Where the key was created/imported; whether key material may be exported |
| Lifecycle | state, createdAt, activatedAt, retiredAt, destroyAfter | Tracks when the key is allowed for use, retired, or pending destruction |
| Permissions and accountability | owner, tenant, policyId, allowed operations | Ties the key to an owner, data scope, and access permissions |
| Governance/auditing | rotation policy, audit reference, change reason | Supports investigation, rotation, and control compliance |

The field names are an **illustrative model**, not a mandatory schema for every KMS. For example, each provider has different models for versions, aliases, states, and provider-managed keys. A **createdAt** field does not mean a key expires automatically unless governed by a defined policy.

### 3.1. Key Metadata vs. Per-Encryption Metadata

The two types often appear side by side but have different scopes:

| Belongs to Key / Key Version | Belongs to Ciphertext / Encryption Operation |
|---|---|
| keyId, keyVersion, key purpose, lifecycle state | nonce/IV, authentication tag, AAD/context |
| Permitted algorithms, IAM/KMS policy, key origin | Algorithm/mode actually used for ciphertext, ciphertext format |
| Key usage permissions, activation/destruction times | Identifier and version of the key **actually used** to encrypt the record |

For example: a **nonce** is not a fixed attribute of an AES key; each GCM encryption requires its own nonce. Conversely, key ID and version link a ciphertext to a specific key. Storing a key ID in a record does not by itself prove the record was created by that key; authenticity must rely on access control, cryptographic verification, and appropriate binding mechanisms.

### 3.2. Metadata Is Not Necessarily Harmless

Metadata usually does not need to be kept secret like a private key, yet it can still reveal org charts, tenant identities, service names, storage regions, deployment timestamps, and rotation history. Furthermore, an attacker with permission to modify metadata can:

- Change the key ID/version reference so data fails to decrypt or points to the wrong key.
- Alter status/policy to attempt using a disabled key.
- Swap the algorithm or context where the application lacks validation, causing verification errors or opening paths to key substitution.
- Erase owner trails and change history, degrading auditability.

Therefore, metadata requires **read/write access control, integrity checks, version management, and auditing**, even though most fields are not cryptographic secrets.

## 4. Relationship Between Material, Metadata, and KMS/HSM

A good design separates **where operations on keys execute** from **where the application stores identifiers, policies, and ciphertexts**:

~~~mermaid
flowchart LR
    A["Application"] -->|"Sends key ID and authorized request"| K["KMS/HSM"]
    K -->|"Executes with protected KEK/private key"| K
    K -->|"Permitted result: wrapped DEK, signature, plaintext DEK if API supports"| A
    A -->|"Stores ciphertext + data needed for decryption"| D[("Data Store")]
    M[("Metadata/policy/audit")] <-->|"Identity, lifecycle, permissions, events"| K
    A -->|"References key ID/version"| M
~~~

A **KMS (Key Management Service)** provides APIs for managing and using keys, access control, states, and usually integrated auditing. An **HSM (Hardware Security Module)** is a dedicated hardware boundary that protects keys and executes cryptographic operations per device design. A KMS can use an HSM underneath; they are not synonymous, and neither implies every API allows exporting plaintext keys.

For example, with a **non-exportable** private key, the application sends the data or digest to be signed via a supported API and receives the signature. The application never sees the private key; it uses a **key ID/handle** to designate the object and requires permission to perform the **Sign** operation. The public key is published for signature verification, but must be accurately bound to the issuer/identity to prevent substitution.

### 4.1. Envelope Encryption: Which Part Is Key Material, Which Is Metadata?

Envelope encryption typically uses a **DEK** to encrypt data and a **KEK** to protect the DEK:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant KMS as KMS/KEK
    participant DB as Storage
    App->>KMS: GenerateDataKey(key reference, context)
    KMS-->>App: plaintext DEK + wrapped DEK
    Note over App: Use plaintext DEK temporarily for AES-GCM
    App->>DB: ciphertext + nonce + tag + wrapped DEK + key reference
    Note over App: Minimize plaintext DEK lifetime in memory
    App->>KMS: Decrypt/Unwrap(wrapped DEK, context) when needed
    KMS-->>App: plaintext DEK if authorized
    App->>DB: Read ciphertext to decrypt in application
~~~

Classification of components stored in a record:

| Component | Classification | Notes |
|---|---|---|
| **plaintext DEK** | Plaintext key material, **secret** | Exists only temporarily in trusted processing; never write to logs, DB, or telemetry |
| **wrapped DEK** | Encrypted key material | May be stored with ciphertext, yet still requires access control, integrity, and a secure KEK |
| **KEK** | Secret key material | Prefer keeping in KMS/HSM with distinct wrap/unwrap permissions |
| **keyId/keyVersion** | Reference metadata | Store enough info to locate the right key or version during decryption |
| **nonce, tag, AAD, format version** | Per-encryption metadata or authentication component | Nonce need not be secret, but GCM requires per-key uniqueness; AAD must match on decryption |
| **ciphertext** | Encrypted data | Not key material; ciphertext and tag must be protected from unauthorized modification |

In Java/JCA, the **AES/GCM/NoPadding** output from **doFinal** normally contains the ciphertext concatenated with the authentication tag. When using this format, do not store a dummy extra tag or assume the tag has automatically been split into a separate field.

Illustrative storage record example (the encoded values below are placeholders, **not real keys**):

~~~json
{
  "formatVersion": 1,
  "keyId": "kms-key/customer-pii",
  "keyVersion": "v3",
  "wrappedDek": "<base64-encrypted-DEK>",
  "algorithm": "AES-256-GCM",
  "nonce": "<base64-of-12-byte-nonce>",
  "ciphertextWithTag": "<base64-ciphertext-and-16-byte-tag>",
  "aadContext": {
    "tenantId": "tenant-42",
    "dataType": "customer-pii"
  }
}
~~~

In this record, **wrappedDek** does not turn into "ordinary metadata" merely because it is stored as a Base64 string. Base64 is only a representational encoding, not a security control. **aadContext** holds data authenticated but not encrypted by AEAD; place only non-secret data in AAD. Define a **consistent, unambiguous** byte encoding for AAD between encryption and decryption, avoiding reliance on arbitrary JSON key ordering.

## 5. Java Example: Key Material in Memory, Metadata Accompanying Ciphertext

This code uses Java 17+ and the standard library to **illustrate data boundaries**, not a production key manager. **SecretKey** is key material passed into the method. **EncryptedPayload** holds only identifiers, version, and values needed to read the ciphertext.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class KeyMaterialExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int NONCE_BYTES = 12; // 96-bit nonce
    private static final int TAG_BITS = 128;

    public record EncryptedPayload(
            String keyId,
            String keyVersion,
            String algorithm,
            String nonceBase64,
            String ciphertextWithTagBase64
    ) {}

    public static EncryptedPayload encrypt(
            SecretKey dek, String keyId, String keyVersion,
            byte[] plaintext, String tenantId
    ) throws GeneralSecurityException {
        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, dek, new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(tenantId.getBytes(StandardCharsets.UTF_8));
        byte[] ciphertextWithTag = cipher.doFinal(plaintext);

        return new EncryptedPayload(
                keyId, keyVersion, "AES-256-GCM",
                Base64.getEncoder().encodeToString(nonce),
                Base64.getEncoder().encodeToString(ciphertextWithTag)
        );
    }

    public static byte[] decrypt(
            SecretKey correctDek, EncryptedPayload payload, String tenantId
    ) throws GeneralSecurityException {
        if (!"AES-256-GCM".equals(payload.algorithm())) {
            throw new GeneralSecurityException("Unsupported algorithm");
        }
        byte[] nonce = Base64.getDecoder().decode(payload.nonceBase64());
        if (nonce.length != NONCE_BYTES) {
            throw new GeneralSecurityException("Invalid nonce length");
        }
        byte[] ciphertextWithTag = Base64.getDecoder()
                .decode(payload.ciphertextWithTagBase64());

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, correctDek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(tenantId.getBytes(StandardCharsets.UTF_8));
        return cipher.doFinal(ciphertextWithTag); // Wrong tag/AAD => fails
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey exampleDek = generator.generateKey();

        EncryptedPayload stored = encrypt(
                exampleDek, "local-demo-key", "v1",
                "Sensitive information to protect".getBytes(StandardCharsets.UTF_8),
                "tenant-42");

        byte[] restored = decrypt(exampleDek, stored, "tenant-42");
        System.out.println(new String(restored, StandardCharsets.UTF_8));
        // Never print exampleDek.getEncoded() or plaintext DEK to logs.
    }
}
~~~

**Points to understand when moving to production:**

1. **keyId** and **keyVersion** in the example are only labels. The **decrypt** method receives **correctDek** directly; the label strings themselves **do not verify** that it is the right key. In a real system, the KMS/repository layer must map and validate ID/version against policy.
2. Generating a key via **KeyGenerator** is suitable for illustrating Java/JCA. In real envelope encryption, the DEK can be generated by the KMS and supplied alongside **wrapped DEK**, or generated within an equivalently controlled design. Never persist plaintext DEKs in application configuration.
3. A 96-bit random nonce must be **unique for each encryption with the same DEK**. At high encryption volume, analyze nonce collision probability, limit data/operation count per key, and consider collision-free nonce allocation mechanisms; do not use an auto-resetting counter when multiple instances share a key.
4. **AES-GCM** verifies the tag on decryption. A wrong key, nonce, ciphertext, tag, or AAD normally causes verification failure; never automatically "try every key" or skip verification to obtain plaintext.
5. The example uses **tenantId** as AAD to bind ciphertext to a tenant. With multiple AAD fields, use a canonical, versioned serialization format clearly specifying every protected component. Tenant access policies must still be checked independently.

## 6. How Does Metadata Control the Key Lifecycle?

A key can pass through the following conceptual states; exact state names and valid transitions depend on the KMS:

~~~mermaid
stateDiagram-v2
    [*] --> Created: Create/import key material
    Created --> Active: Activate per policy
    Active --> Disabled: Disable
    Disabled --> Active: Re-enable if permitted
    Active --> Retired: Stop using for new data
    Retired --> Disabled: Block all operations
    Disabled --> PendingDeletion: Schedule destruction
    PendingDeletion --> Destroyed: Waiting period completes
    Destroyed --> [*]
~~~

This is a **conceptual** diagram, not a vendor API guarantee. Some platforms do not have a separate **Retired** state; the system can implement it via aliases/policies and keep old versions under **decrypt-only** permissions.

| Event | Does Material Change? | What Must Metadata/Policy Do? |
|---|---|---|
| Key creation | Yes, new material is generated | Record key ID, algorithm, purpose, owner, storage location, initial state |
| Activation | Usually no | Permit the right operations and principals, record effective timestamp |
| Usage | Not necessarily | Check permissions, state, and purpose; write corresponding audit entry |
| Rotate DEK | **Yes**, creates new DEK | New ciphertexts reference the new DEK; old data needs re-encryption if truly changing keys |
| Rotate KEK | **Yes**, creates new KEK/version | Can rewrap DEKs without re-encrypting entire payloads, depending on design |
| Revoke/disable | Possibly **no** | Block corresponding operations; assess impact on legacy data and backups |
| Destroy key | Yes, material is destroyed/unusable | Record destruction, audit evidence; data requiring that key may become unrecoverable |

**Rotation is not the same as revocation or destruction.** Rotation introduces new key material or a new key version into service; revocation/disabling blocks usage permissions; destruction renders material unusable, usually irreversibly. Simply renaming an alias from **v2** to **v3** does not automatically re-encrypt data created with **v2**.

Additionally, the period for encrypting new data with an old key may end before the time decryption capability is disabled. This is why metadata needs to represent **usage rights by purpose and state**, rather than just an **active=true/false** flag.

## 7. Two Scenarios Requiring Special Distinction

### 7.1. Digital Signatures: Public Keys Are Material Too

Suppose the invoice service has signing key version **sign-7**. The private key sits in an HSM; the service signs via API. The public key is published so recipients can verify signatures.

- **Material:** private key, public key.
- **Key metadata:** key ID, version, signing algorithm, **sign** purpose, validity state, owner, HSM reference.
- **Signature/document metadata:** key ID used for verification, algorithm in an accepted format, signature, and certificate information if present.

Verifiers must fetch the public key from a **trusted** source and validate the binding between the key, signing organization, and policy; blindly trusting a **kid** value taken from an untrusted header can lead to **key substitution**. When switching to a new signing key, the system typically still needs a way to verify historical signatures with the old public key, per retention policies and verification validity periods.

### 7.2. Multi-Tenant: ID, AAD, and Access Permissions Must Align

Suppose two tenants use two different KEKs. The system must ensure:

- Tenant A only has permission to call **GenerateDataKey/Decrypt** on key resources authorized for A.
- A's ciphertext stores the **correct key/version reference and wrapped DEK**; requests from B must not be allowed to freely choose A's reference.
- Tenant identity and required business binding details are passed into **AAD/encryption context** per API, and re-verified on decryption.
- Administrators may only modify lifecycle/owner/policy fields per explicit permissions; changes are audited.

**AAD does not replace IAM**, and IAM does not replace ciphertext authentication. One control protects permission to call the service; the other protects the cryptographic binding of the data.

## 8. Common Risks and Defenses

| Design Flaw | Consequence | Priority Control |
|---|---|---|
| Storing raw AES keys/private keys in Git, exposed env vars, logs, or regular DBs | Material leakage, forged decryption/signing | Use proper KMS/HSM/secret store; restrict export; never log material |
| Thinking Base64 or wrapped DEKs "need no protection" | Key-ciphertext leakage and info aiding attacks | Classify wrapped keys as sensitive data; protect KEK, read access, and integrity |
| Storing only the current alias, without enough info to find the key used | Cannot decrypt legacy records after rotation | Store version/identifier references per KMS contract alongside wrapped DEK |
| Reusing AES-GCM nonces with the same key | Breaks GCM confidentiality and integrity guarantees | Design per-key unique nonces; allocate safely across instances |
| Allowing arbitrary changes to keyId, algorithm, or AAD | Decryption errors, wrong key selection, or key substitution attacks | Validate algorithms, constrain references, bind AAD, and check permissions |
| Sharing one key for encryption and signing or across tenants without isolation | Increases blast radius on key compromise | Separate keys by purpose/tenant/sensitivity; least privilege |
| Destroying a KEK before handling legacy data | Inability to unwrap DEKs, causing data loss | Plan rewrap/recovery, test data and backups before destruction |
| Not auditing usage and policy changes | Hard to detect unauthorized use, hard to trace | Log actor, action, resource ID/version, time, outcome; strip secrets and plaintext |

Note: "non-exportable" is a property that narrows the exposure surface for **material**, but it does not stop a principal granted **Sign/Decrypt** permission from abusing the key. Therefore, usage permission controls, quotas, role separation, and anomaly monitoring are needed alongside keeping keys in an HSM.

## 9. Checklist When Designing a Key Registry

Before putting a key management store into service, verify:

1. **Clearly define key types:** symmetric/asymmetric, DEK/KEK/signing, size, algorithm, and permitted purposes.
2. **Do not confuse references with material:** key IDs, aliases, and handles are not plaintext keys; wrapped keys are still encrypted material.
3. **Stable identifiers:** store sufficient key ID, version, and wrapping info to decrypt/verify historical signatures; define alias semantics during rotation.
4. **Clear lifecycle policies:** who can create, activate, rotate, disable, and schedule destruction; when old keys may still decrypt/verify.
5. **Least privilege:** separate policy administration from key usage permissions; separate wrap, unwrap, sign, and verify if the service allows.
6. **Data binding:** ensure unique nonces when using GCM, validate AAD/encryption context, and validate key references at the application layer.
7. **Investigatable auditing:** record resource ID, action, principal, timestamp, success/failure status; never log material, plaintext, or secret-bearing context.
8. **Recovery and destruction:** understand backups, deletion waiting periods, impact scope of KEK destruction, and decryption capability for retained data.

## 10. Self-Check with a Scenario

A service stores **ciphertext**, **nonce**, **wrapped DEK**, **keyId**, and **keyVersion** in a data table. After six months, an administrator updates the KEK alias to a new version; the service must still read old data.

**Analysis:** ciphertext is encrypted data; nonce is an encryption-operation parameter; wrapped DEK is **key material in protected form**; keyId and keyVersion are **reference metadata**. Changing an alias does not mean old wrapped DEKs are automatically rewrapped. The service must retain the ability to unwrap with the right old KEK or perform a controlled **rewrap** and update corresponding references/versions. Only after verifying data and recovery paths should disabling/destroying the old key be scheduled.

**Key takeaway:** Protecting key material preserves secrecy and cryptographic capability; managing key metadata ensures the system selects the right key, enforces the right permissions, tracks the lifecycle, and recovers data. Both are security components of the system.
