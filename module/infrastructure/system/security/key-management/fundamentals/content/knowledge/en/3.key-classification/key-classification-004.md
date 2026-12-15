# Wrapping Key – A Key Used to Wrap and Protect Another Key

A **wrapping key** is a cryptographic key used to **protect the material of another key** while that key is stored, transmitted between components, or migrated across key management domains. This protective action is called **key wrapping**; recovering the wrapped key is called **key unwrapping**. The wrapping key is typically a **KEK (Key Encryption Key)**; the wrapped key is typically a **DEK (Data Encryption Key)**, though it can be another key type if permitted by the mechanism and policy.

Within the **Key Classification** topic of module **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, wrapping keys connect symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing. Recognizing the KEK role accurately helps design the key lifecycle from **generation, provisioning, storage, usage, rotation, and revocation to destruction**, while preventing data loss or key exposure from operational mistakes.

> **Important:** A wrapping key protects **another key**, and is not implicitly used to encrypt application data. A system can keep the KEK inside a KMS/HSM and allow applications to wrap/unwrap only through authorized APIs.

## 1. What Is a Wrapping Key Used For?

Suppose an application needs to store a sensitive file:

1. Generate a **random DEK** to encrypt the content using an appropriate data encryption algorithm, such as AES-GCM.
2. Use a **KEK** to wrap the DEK following a standard key-wrapping mechanism.
3. Store the **data ciphertext**, the **wrapped DEK**, and required metadata (key ID/version, algorithm, nonce, context).
4. When reading the file, an authorized application performs **unwrap** to recover the DEK, then decrypts and verifies data integrity.
5. Minimize the duration the DEK exists in plaintext in memory and never log plaintext DEKs/KEKs.

~~~mermaid
flowchart TD
    DATA["Plaintext data"] --> E["Encrypt with DEK"]
    DEK["DEK"] --> E
    E --> C["Data ciphertext"]
    DEK --> W["Wrap DEK"]
    KEK["Wrapping key / KEK: KMS-HSM"] --> W
    W --> WD["Wrapped DEK"]
    C --> STORE["Store ciphertext + wrapped DEK + metadata"]
    WD --> STORE
    STORE --> R["Authorized reader application"]
    R --> UW["Unwrap DEK"]
    KEK --> UW
    UW --> D["Decrypt and verify data"]
    STORE --> D
~~~

This is the common **envelope encryption** pattern: large data is processed with efficient symmetric encryption, while a KEK protects the DEKs. A single KEK can wrap many DEKs, though the broader the KEK's scope, the larger the blast radius if it is compromised, abused, or accidentally destroyed.

Key wrapping does not have to use asymmetric keys: a KEK can be a **symmetric key**. In key exchange workflows, a recipient's public key can also participate in protecting a session key via asymmetric encryption or standardized hybrid protocols.

## 2. How Does a Wrapping Key Differ from a DEK, Master Key, and Key Pair?

| Key Type | Responsibility | Example |
| --- | --- | --- |
| **DEK** | Encrypts/decrypts application data. | Dedicated AES-256-GCM key for a file or batch of records. |
| **KEK / wrapping key** | Wraps/unwraps other key material. | AES-KW key held inside a KMS. |
| **Root/master key** | Protects lower-tier keys in a key hierarchy; exact role varies by architecture. | Root key managed by an HSM to protect KEKs. |
| **Private key** | Secret component of a key pair used for signing, decryption, or key agreement depending on algorithm. | RSA-OAEP private key used to decrypt protected key material. |
| **Public key** | Public component of a key pair used for verification, encryption, or key agreement depending on algorithm. | Recipient's public key for key transport. |

**KEK and wrapping key are often used nearly interchangeably**, yet a key's name does not determine its usability: check **key usage**, algorithm, API permissions, and operational scope. For example, Ed25519 is a digital signature algorithm, not used directly to wrap DEKs; X25519 serves key agreement and requires an appropriate key derivation and protection protocol to form a key transport solution.

### Differences Between Key Wrapping and Data Encryption

| Criterion | Data Encryption | Key Wrapping |
| --- | --- | --- |
| Input object | Files, records, or messages. | Key material and design-specific metadata. |
| Goal | Confidentiality and usually content authentication. | Key confidentiality and detecting modification of the wrapped key. |
| Common mechanisms | AES-GCM, appropriate AEAD. | AES-KW, AES-KWP, properly configured AEAD, or standard asymmetric/hybrid schemes. |
| Output | Ciphertext, nonce/tag, and metadata. | Wrapped key plus information needed to unwrap. |
| Sensitive permissions | Data/DEK access. | Unwrap, KEK administration, and key export permissions. |

Never take an arbitrary encryption mode and call it key wrapping: **AES-ECB, XOR, raw RSA, or unauthenticated CBC** do not meet key material protection requirements.

## 3. Standard Key Wrapping Mechanisms

**AES Key Wrap (AES-KW, RFC 3394)** uses AES to wrap keys with standardized format integrity verification. The standard form applies to inputs meeting specific length constraints, typically multiples of 64 bits and at least 128 bits long.

**AES Key Wrap with Padding (AES-KWP, RFC 5649)** supports more flexible input lengths via standardized padding.

**AEAD, such as AES-GCM**, can also protect key material within a properly designed protocol. AES-GCM requires **non-repeating nonces for the same key**, authenticates the ciphertext, and can use **AAD** (additional authenticated data) to bind context. When unwrapping, the AAD must match the exact value used during encryption.

**Asymmetric or hybrid encryption**, such as RSA-OAEP or HPKE, supports protecting or transporting keys under their respective algorithms and protocols. RSA-OAEP has bounded input size; never encrypt large data directly with RSA or use RSA without secure padding.

**Important distinction:** AES-KW has no AAD field like AES-GCM. Storing tenant ID, key ID, or purpose alongside a wrapped key **does not automatically bind those values cryptographically**. The system must authenticate metadata and usage permissions, or use a protocol/mechanism that supports context binding.

## 4. Wrapping Keys in KMS and HSM

A **KMS (Key Management Service)** provides APIs and policies to manage keys. An **HSM (Hardware Security Module)** provides a hardware boundary to protect key material and perform certain cryptographic operations; a KMS may use an HSM behind the scenes. Actual capabilities depend on the provider and configuration.

In a KMS-backed envelope encryption model:

1. An administrator generates the KEK and configures its algorithm, scope, owner, environment, and usage permissions.
2. The application calls the DEK generation/wrapping mechanism supported by the KMS. In some services, the data key generation API returns both a plaintext DEK and an encrypted DEK; this is **provider-specific API behavior**, not a property of every KMS.
3. The application uses the DEK to encrypt data, storing the ciphertext and wrapped DEK.
4. Authorized decrypting applications call the KMS to unwrap/decrypt the DEK; the KEK can remain **non-exportable**.
5. The KMS logs activity per configured audit capabilities; the application continues managing the DEK's lifecycle in memory and caches.

Keeping the KEK non-exportable from KMS/HSM reduces the risk of leaking **KEK bytes**, yet **an attacker with unauthorized unwrap API permissions** can still obtain plaintext DEKs if the API returns DEKs. Therefore, controlling **key usage** permissions is just as critical as protecting the key material itself.

### Access Permissions Should Be Separated

- **Wrap:** creates wrapped keys to store new DEKs.
- **Unwrap:** recovers DEKs to read data; typically requires heightened protection.
- **Rotate/disable/delete:** administers the wrapping key lifecycle.
- **Grant/revoke:** modifies key usage or management permissions.

Apply **least privilege**, workload identities, separation of duties, environment separation, per-tenant/application constraints, and anomaly monitoring for unwrap calls. Never rely on a client-supplied key alias to determine data access permissions.

## 5. Java 17+ Example: AESWrap Protecting a DEK, AES-GCM Protecting Data

The following example uses the **Java Cryptography Architecture (JCA)** to illustrate two layers: AES-GCM encrypting data with a DEK, and AESWrap wrapping the DEK with a KEK. For simplicity, both keys are generated in memory; high-assurance production deployments should keep the KEK in a KMS/HSM and call APIs by key ID.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class WrappingKeyDemo {
    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey kek = generator.generateKey();
        SecretKey dek = generator.generateKey();

        // Each AES-GCM encryption under the same DEK requires a unique nonce.
        byte[] nonce = new byte[12];
        new SecureRandom().nextBytes(nonce);
        byte[] context = "tenant-A|invoice-123|v1"
                .getBytes(StandardCharsets.UTF_8);

        Cipher dataEncryptor = Cipher.getInstance("AES/GCM/NoPadding");
        dataEncryptor.init(
                Cipher.ENCRYPT_MODE, dek, new GCMParameterSpec(128, nonce));
        dataEncryptor.updateAAD(context);
        byte[] ciphertext = dataEncryptor.doFinal(
                "Invoice to protect".getBytes(StandardCharsets.UTF_8));

        // KEK wraps DEK, never encrypts invoice data directly.
        Cipher wrapper = Cipher.getInstance("AESWrap");
        wrapper.init(Cipher.WRAP_MODE, kek);
        byte[] wrappedDek = wrapper.wrap(dek);

        // Store ciphertext + wrappedDek + nonce and authenticated metadata.
        // Never store plaintext KEK/DEK alongside ciphertext.

        Cipher unwrapper = Cipher.getInstance("AESWrap");
        unwrapper.init(Cipher.UNWRAP_MODE, kek);
        SecretKey recoveredDek = (SecretKey) unwrapper.unwrap(
                wrappedDek, "AES", Cipher.SECRET_KEY);

        Cipher dataDecryptor = Cipher.getInstance("AES/GCM/NoPadding");
        dataDecryptor.init(
                Cipher.DECRYPT_MODE, recoveredDek, new GCMParameterSpec(128, nonce));
        dataDecryptor.updateAAD(context);
        byte[] plaintext = dataDecryptor.doFinal(ciphertext);

        System.out.println(new String(plaintext, StandardCharsets.UTF_8));
        Arrays.fill(plaintext, (byte) 0); // Only clears this array copy.
    }
}
~~~

Explanation:

- **kek** is the wrapping key, **dek** is the data encryption key; never mix their purposes.
- **AESWrap** protects the DEK material and verifies format/integrity of the wrapped DEK upon unwrapping.
- **AES/GCM/NoPadding** provides ciphertext authentication with a 96-bit nonce and 128-bit tag. **Never reuse a nonce with the same DEK** across different encryptions.
- **updateAAD(context)** binds the data ciphertext to context metadata. `AESWrap` in this example **does not automatically bind** the wrapped DEK to the tenant; a real system must verify metadata and corresponding application authorization.
- **Arrays.fill** clears only the specified plaintext array contents; it does not guarantee erasure of every copy on the heap, dumps, or logs.
- `AESWrap` variant names and support may depend on the provider/JDK. The example omits persistent storage, error management, authorization, auditing, and recovery planning.

Never place plaintext KEKs or DEKs in source code, logs, error trackers, or unprotected backups. Receiving plaintext DEKs inside an application always requires memory and access controls.

## 6. KEK Rotation, DEK Rewrapping, and Data Key Replacement

**Rotate KEK** means transitioning to a new wrapping key or KEK version to wrap other keys. **Rewrap** means moving a DEK from an old KEK's protection to a new KEK, potentially via a KMS service. **Rotate DEK** means generating a new DEK; protecting old data under the new DEK generally requires decrypting and re-encrypting the data.

| Operation | What Changes | Must Application Data Be Re-encrypted? |
| --- | --- | --- |
| **Rotate KEK** | New KEK is used for new wrap operations. | Not necessarily. |
| **Rewrap DEK** | Wrapped DEK is protected by the new KEK. | Usually unnecessary if the DEK did not change. |
| **Rotate DEK** | Replaces the key directly encrypting data. | Usually requires re-encrypting old data to migrate all data to the new DEK. |
| **Re-encrypt data** | Produces new data ciphertext under a new key/policy. | Yes. |

Procedure to replace an old KEK **K1** with a new KEK **K2**:

1. Create K2 and configure permissions, algorithm, key ID/version; verify unwrap capability.
2. Switch new wrap operations to K2; stop using K1 for new data.
3. Rewrap legacy DEKs that remain active; prefer a KMS re-encryption API if supported to avoid bringing DEKs into applications.
4. Update metadata **consistently** and ensure idempotent retries do not corrupt versions; preserve recoverability upon mid-flight failure.
5. Reconcile ciphertexts, wrapped DEKs, cross-region replicas, and backups; verify the decryption path.
6. Disable/destroy K1 only after all retained data and copies have a valid decryption path and retention policies permit.

**Do not equate KEK rotation with remediating a DEK leak:** if a plaintext DEK was exposed, merely rewrapping that DEK under a new KEK **does not eliminate the danger of the old DEK**. Affected data may need to be re-encrypted with a fresh DEK and handled via incident response procedures.

## 7. Multi-Tenant Design and Blast Radius Limits

A SaaS platform has three tenants A, B, and C; each file has its own DEK. Consider two options:

| Option | Advantages | Risks / Considerations |
| --- | --- | --- |
| **One shared KEK** wrapping DEKs for multiple tenants | Fewer KEK objects, simpler administration. | If unwrap permissions are not tenant-bound or the KEK is accidentally deleted, multiple tenants are affected. |
| **Dedicated KEK per tenant** | Separates policies, isolates impact when administering or destroying a single tenant's key. | Increases key count, cost, quotas, state tracking, and backup management. |

If tenant B requests data deletion, **you cannot simply destroy a shared KEK** because A/C's data would also become undecryptable. If B has a dedicated KEK, destroying KEK-B can form part of a **crypto-shredding** strategy, yet it is effective only when no DEK copies, plaintext, KEKs, caches, or other recovery paths remain capable of decrypting B's data.

A wrapped DEK does not inherently "know" which tenant it belongs to. Caller tenant identity must be authenticated, permissions verified at both KMS and application, and relevant context protected using AAD/encryption context or an appropriate protocol. User-supplied key IDs must never serve as proof of key ownership.

## 8. Auditing and Wrapping Key Lifecycle

| Stage | Controls Needed | Potential Consequence If Done Wrong |
| --- | --- | --- |
| **Generate / Provision** | Generate KEK via CSPRNG/KMS-HSM, set ID, algorithm, usage, owner, environment. | Weak key, purpose confusion, unclear scope. |
| **Storage** | Restrict KEK export, separate KEK from DEK/ciphertext, protect backups and replicas. | KEK leak compromises many DEKs. |
| **Usage** | Enforce wrap/unwrap authorization, bind tenant/context, log audits. | Unauthorized DEK unwrapping even without exporting KEK. |
| **Rotation** | Version KEK, rewrap DEKs, reconcile data and backups. | Inability to recover historical data. |
| **Revocation / Disabling** | Block suspected compromised KEK usage, handle unwrapped DEKs and related keys. | Old keys continue being abused via caches or un-updated services. |
| **Destruction** | Verify all dependent wrapped DEKs, copies, and recovery needs before deletion. | Permanent data loss or unexpected key recoverability. |

Audit records should log **who**, **when**, **key ID/version**, **wrap/unwrap operation**, **purpose or tenant**, **authorization decision**, and **request ID**. Never log plaintext KEKs/DEKs, secrets, or sensitive data payloads. For destruction or permission changes on critical keys, enforce approvals and separation of duties proportional to risk.

## 9. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Storing plaintext KEK next to wrapped DEK | Eliminates the key protection layer. | Keep KEK inside KMS/HSM or tightly restricted key storage. |
| Granting many workloads unwrap access to all KEKs | One compromised service can unwrap many DEKs. | Least privilege, tenant/workload isolation, context verification. |
| Implementing custom wrapping via ECB, XOR, or raw RSA | Lacks required cryptographic properties and invites protocol flaws. | Use AES-KW/KWP, appropriate AEAD, or vetted asymmetric standards. |
| Using AES-GCM to wrap while reusing nonces | Can destroy confidentiality and integrity of protected data. | Guarantee unique nonces under the same key. |
| Storing only wrapped DEK, forgetting key ID/version | Cannot identify which KEK unwraps during rotation or recovery. | Store versioned metadata and protect its integrity. |
| Letting clients supply tenant/key ID unchecked | Enables cross-tenant unwrapping or context tampering. | Verify caller identity, ACLs, and cryptographic context. |
| Destroying old KEK immediately after rewrapping, forgetting backups | Old backups lose decryption capability. | Inventory all copies and test recovery workflows. |
| Rotating only the KEK after a DEK leak | Data remains encrypted under the exposed DEK. | Rotate DEK and re-encrypt affected data. |

## 10. Self-Check Questions

1. How does a wrapping key differ from a DEK, and why are these two roles typically separated?
2. Is a KEK that cannot be exported from an HSM still at risk of abuse?
3. When does rewrapping a DEK avoid re-decrypting and re-encrypting the underlying data ciphertext?
4. Why must key ID, KEK version, and authenticated metadata be stored alongside a wrapped DEK?
5. What consequences can arise from destroying a KEK shared across multiple tenants?
6. If a DEK is compromised, is rotating only the KEK sufficient to protect old ciphertexts?

**Key Takeaway:** A wrapping key forms the foundation of **protecting keys with keys**. Security comes not only from the wrapping algorithm itself, but also from separating KEK and DEK, controlling unwrap permissions, managing metadata and versions, KMS/HSM auditing, and planning rotation, revocation, and destruction across all dependent data.
