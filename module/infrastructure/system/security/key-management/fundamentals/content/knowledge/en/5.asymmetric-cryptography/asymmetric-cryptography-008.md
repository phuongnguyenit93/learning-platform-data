# Public Key Encryption

## 1. What Is Public Key Encryption?

**Public key encryption** is an asymmetric cryptographic mechanism that allows one party to encrypt information using a recipient's **public key**, while the recipient uses the corresponding **private key** to decrypt. The public key can be distributed to many parties; the private key must be protected and used only by authorized entities.

For example, system A needs to send a secret to system B when the two sides do not already share a symmetric key. A can obtain **B's trusted public key** to encrypt a secret or session key. B uses the matching private key to decrypt it. Anyone capturing only the ciphertext and B's public key cannot feasibly recover the secret if the algorithm, parameters, randomness source, and implementation are secure.

In the **Asymmetric Cryptography** chapter of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, public key encryption is the bridge between asymmetric cryptography, symmetric cryptography, digital signatures, **KMS/HSM**, and **envelope encryption**. To make a system genuinely secure, the full key lifecycle must be managed from **generation, provisioning, storage, usage, and rotation to revocation and destruction**, alongside access controls and audit logs.

> **Key principle:** Anyone can encrypt information using B's public key. Therefore, a ciphertext successfully decrypted by B **does not prove who the sender is**, and the mere presence of a public key in a system **does not prove it belongs to B**.

## 2. Two Keys Serve Different Roles

An asymmetric key pair typically consists of:

- **Public key:** Permitted to be published, used to encrypt or participate in key establishment per the algorithm. Although it need not be kept secret, **its origin and binding to the recipient's identity must be authenticated**.
- **Private key:** Secret value used to decrypt in public-key encryption schemes or participate in other private-key operations. Key export must be restricted, stored in an appropriate vault such as HSM/KMS where possible, with usage operations and recovery options controlled.

Depending on the algorithm, key pairs intended for **encryption/decryption**, **digital signatures**, or **key agreement** have different purposes. Never assume a single key pair is permitted or appropriate for every operation.

| Operation | Key Used at Sender | Key Used at Recipient / Verifier | Primary Objective |
| --- | --- | --- | --- |
| **Public key encryption** | Recipient's public key | Recipient's private key | Maintain secrecy from parties not holding the private key |
| **Digital signature** | Signer's private key | Signer's trusted public key | Verify integrity and origin bound to the key's identity |
| **Key agreement** | One side's secret key and the other's public key, per protocol | Other side's secret key and peer's public key | Establish a shared secret to derive session keys |

**Never explain a digital signature as "encrypting with the private key."** Digital signatures use distinct algorithms and verification rules; a public key is not a tool to "decrypt a signature" in the sense of recovering confidential content. Similarly, encrypting with a public key does not replace a digital signature.

### 2.1. Basic Communication Diagram

~~~mermaid
sequenceDiagram
    participant A as Sender A
    participant Directory as Key authentication channel
    participant B as Recipient B
    A->>Directory: Request B's public key
    Directory-->>A: Public key + authentication info
    Note over A: Verify B's exact identity and key usage purpose
    A->>A: Encrypt secret with B's public key
    A->>B: Transmit ciphertext and metadata
    Note over B: Private key is protected
    B->>B: Decrypt using corresponding private key
~~~

The diagram shows a conceptual flow: public-key authentication may rely on certificates, trust anchors, or other trusted key distribution mechanisms; some systems fetch partner public keys directly from a governed configuration store.

## 3. What Public Key Encryption Protects and Does Not Protect

### 3.1. Data Confidentiality

With a modern public-key encryption algorithm properly implemented, someone without the corresponding private key cannot feasibly decrypt the ciphertext. Yet actual security also depends on key generation, key length/parameters, padding, randomness sources, oracle flaws, and where the private key is stored.

A 3072-bit RSA key does not mean the system achieves 3072 bits of security; **classical** strength is commonly estimated at roughly **128 bits**. RSA and ECC key sizes cannot be compared directly to AES key lengths.

### 3.2. Does Not Authenticate the Sender by Itself

Because the public key is public, **anyone holding a valid public key can create a ciphertext for B**. B decrypting successfully only proves the ciphertext matches B's private key, not that A sent it.

If the business requirement needs to identify A, use **digital signatures**, authentication protocols, mTLS, or appropriate application authentication. When combining encryption and signing, use a **properly designed protocol**: check signatures, identities, context, and processing order per specification rather than ad hoc composition of cryptographic primitives.

### 3.3. Does Not Automatically Guarantee the Public Key Belongs to the Intended Recipient

Suppose A intends to send data to B, but attacker M replaces B's public key on the distribution channel with M's public key. A encrypts data for M; M uses M's own private key to read the contents. The encryption algorithm may execute **perfectly**, yet confidentiality toward B fails due to **key substitution**.

Therefore, verifying **key ownership / public-key authenticity** is mandatory: validate certificates and trust chains in PKI, matching identity/SAN, key usage, validity periods, and revocation status per policy; or verify fingerprints via an independent trusted channel if using that model. **Simply downloading a public key file over HTTPS does not guarantee it belongs to the expected business subject** unless the publishing source is verified.

### 3.4. Does Not Prevent Replay or Provide Forward Secrecy by Default

A valid ciphertext can be replayed. If the business logic must not process a command twice, **anti-replay** is needed via request IDs, sequence numbers, business nonces, expirations, and state tracking.

In a scheme where **RSA directly encrypts a secret/DEK to B's static public key**, if B's private key is later compromised and an adversary captured older ciphertexts, they can decrypt those ciphertexts. This design **does not inherently provide forward secrecy**. Protocols like TLS 1.3 use ephemeral key agreement to achieve different security properties; never assume all forms of public-key encryption share the same guarantees.

## 4. Related Algorithms and Mechanisms

### 4.1. RSA-OAEP: Public-Key Encryption with RSA

**RSA** is a family of asymmetric algorithms. To encrypt safely with RSA in approved designs, **RSAES-OAEP** with explicit hash/MGF parameters is generally chosen over raw RSA.

**Never use "textbook RSA"** (direct modular exponentiation without secure padding). Older schemes can face risks when applications leak differing decryption errors; RSA-OAEP is designed to resist known attacks under appropriate standard models, though implementations must still protect private keys and handle errors carefully.

RSA-OAEP only encrypts **messages smaller than the modulus minus padding overhead**, making it unsuitable for encrypting large files.

With RSA-OAEP, maximum plaintext length in bytes is:

\[
mLen \leq k - 2hLen - 2
\]

Where **k** is the RSA modulus length in bytes, and **hLen** is the OAEP hash output length in bytes. Examples:

| Configuration | k (bytes) | hLen (bytes) | Max Plaintext |
| --- | ---: | ---: | ---: |
| RSA-2048 + OAEP SHA-256 | 256 | 32 | **190 bytes** |
| RSA-3072 + OAEP SHA-256 | 384 | 32 | **318 bytes** |
| RSA-4096 + OAEP SHA-256 | 512 | 32 | **446 bytes** |

These sizes apply to RSA-OAEP encryption with the stated moduli and hashes; applications should dedicate RSA to protecting **small symmetric keys** or short secrets, then use symmetric encryption for bulk data.

### 4.2. ECC Is Typically Used via Key Agreement or KEM

Not every elliptic-curve (ECC) algorithm has a direct "encrypt with public key" operation like RSA-OAEP.

- **ECDH/X25519:** Parties combine their own private key and the peer's public key to produce a **shared secret** per protocol. This secret must pass through an appropriate **KDF** to derive encryption keys.
- **ECIES/HPKE:** Hybrid encryption scheme families combining key agreement/encapsulation with a KDF and AEAD per a specific specification. Construction and formats depend on the standard or library used.
- **Ed25519/ECDSA:** Are **digital signature** mechanisms, not APIs for encrypting data with a public key.

Use **vetted hybrid encryption protocols/libraries** rather than assembling ECDH + HKDF + AES-GCM from scratch. Validate public keys, curve/group membership, parameters, context, and permissions per protocol documentation.

### 4.3. KEM and Post-Quantum Encryption

A **Key Encapsulation Mechanism (KEM)** establishes a shared secret for two parties via an encapsulation and a private key used for decapsulation. That secret can serve as KDF input to build symmetric data-protection keys.

Post-quantum mechanisms such as **ML-KEM** are designed for this purpose; KEM public-key/ciphertext sizes **do not directly indicate bits of security** by reading string lengths. For data requiring multi-year confidentiality against quantum risks, organizations should plan migration paths toward cryptographic standards compatible with practical interoperability. **Traditional RSA and ECDH rely on mathematical problems that are not considered post-quantum.**

## 5. Why Use Hybrid Encryption?

**Hybrid encryption** combines two types of mechanisms:

1. **Asymmetric:** Protects or establishes a **DEK (Data Encryption Key)** using the recipient's public key, via RSA-OAEP or a suitable KEM/key-agreement mechanism.
2. **Symmetric:** Uses the DEK to encrypt large content with an **AEAD** such as AES-GCM.

This combination leverages asymmetric cryptography to avoid pre-sharing a secret key while benefiting from efficient symmetric encryption for large payloads.

~~~mermaid
flowchart TD
    P["Plaintext: record/file to send"] --> ENC["AES-GCM with fresh DEK<br/>unique nonce + AAD"]
    RNG["CSPRNG generates AES-256 DEK"] --> ENC
    RNG --> WRAP["RSA-OAEP encrypts DEK<br/>with B's authenticated public key"]
    KEY["B's public key<br/>identity verified"] --> WRAP
    ENC --> ENV["Envelope: ciphertext + tag + nonce + AAD metadata + wrapped DEK + key ID/version"]
    WRAP --> ENV
    ENV --> B["B receives envelope"]
    B --> UNWRAP["B's private key<br/>decrypts wrapped DEK"]
    UNWRAP --> DEC["AES-GCM verifies tag/AAD<br/>and decrypts"]
    B --> DEC
    DEC --> OUT["Plaintext if authentication succeeds"]
~~~

The diagram shows **one RSA-OAEP-based variant of hybrid encryption**; other systems may use KEM, HPKE, or KMS APIs with their own envelope formats.

### 5.1. Data Write and Read Flow

**Sender A:**

1. Obtain B's public key and **verify the exact recipient**, algorithm/purpose, and key state.
2. Generate a sufficiently random **DEK**, such as AES-256 (32 bytes), using CSPRNG or KMS/HSM.
3. Encrypt content using **AES-GCM** with a compliant nonce; use AAD to bind data to authenticated context.
4. Encrypt/wrap the DEK with **B's public key** per RSA-OAEP or the selected scheme.
5. Send/store **ciphertext, tag, nonce, wrapped DEK, key ID, version, and required metadata**, never sending the plaintext DEK.

**Recipient B:**

1. Validate format, identity, access permissions, and key ID/version; enforce input size limits.
2. Use the **corresponding private key** to decrypt/unwrap and recover the DEK.
3. Use the DEK to decrypt with AES-GCM using the matching nonce/AAD/tag; **reject the entire result if authentication fails**.
4. Minimize how long the plaintext DEK stays in memory; log operation/key ID/outcome without writing DEK or plaintext.

### 5.2. Distinguishing Key Roles

| Key or Parameter | Role | Protection Rule |
| --- | --- | --- |
| **Recipient public key** | Used to encrypt/encapsulate the DEK for the recipient | Not secret; must authenticate source, identity, and version |
| **Recipient private key** | Decrypts or decapsulates the DEK | Secret; restrict decryption permissions, prefer HSM/KMS as appropriate |
| **DEK** | Encrypts data using AEAD | Keep secret; protect in wrapped form at rest; limit plaintext lifetime |
| **AES-GCM nonce** | Distinguishes encryptions under the same DEK | Not secret; **must never repeat with the same DEK** |
| **Tag and AAD** | Verifies ciphertext and binds context | Not keys; must validate properly and avoid exposing sensitive data in AAD |

In KMS-based envelope encryption, a **KEK** may be a symmetric key inside KMS/HSM or an asymmetric key per design. The recipient's RSA public key **performs the DEK protection role**, though it is not synonymous with every type of KEK in KMS services.

## 6. Java Example: RSA-OAEP + AES-256-GCM

This example simulates a sender generating an **AES-256 DEK**, encrypting a message with AES-GCM, and using the **recipient's RSA-3072 public key** to wrap the DEK via RSA-OAEP. The recipient uses the RSA private key to recover the DEK and verify the ciphertext.

The example generates the key pair inline for clarity. In production, the recipient key pair must be provisioned and authenticated through a proper key-management process; the private key may reside inside a KMS/HSM and never be exported.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.spec.MGF1ParameterSpec;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.OAEPParameterSpec;
import javax.crypto.spec.PSource;
import javax.crypto.spec.SecretKeySpec;

public class PublicKeyEncryptionDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final OAEPParameterSpec OAEP_SHA256 =
            new OAEPParameterSpec(
                    "SHA-256",
                    "MGF1",
                    MGF1ParameterSpec.SHA256,
                    PSource.PSpecified.DEFAULT
            );

    public static void main(String[] args) throws Exception {
        // Illustrative only: B creates RSA pair; A must authenticate B's public key.
        KeyPairGenerator rsaGenerator = KeyPairGenerator.getInstance("RSA");
        rsaGenerator.initialize(3072, RNG);
        KeyPair recipient = rsaGenerator.generateKeyPair();

        // A generates a fresh DEK to encrypt one message.
        KeyGenerator aesGenerator = KeyGenerator.getInstance("AES");
        aesGenerator.init(256, RNG);
        SecretKey dek = aesGenerator.generateKey();

        byte[] nonce = new byte[12]; // 96-bit GCM nonce
        RNG.nextBytes(nonce);
        byte[] aad = "recipient:B|document:42|version:1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "Secret data sent to B"
                .getBytes(StandardCharsets.UTF_8);

        Cipher aesEncrypt = Cipher.getInstance("AES/GCM/NoPadding");
        aesEncrypt.init(Cipher.ENCRYPT_MODE, dek,
                new GCMParameterSpec(128, nonce));
        aesEncrypt.updateAAD(aad);
        byte[] ciphertextWithTag = aesEncrypt.doFinal(plaintext);

        // Wrap DEK with B's public key; never encrypt large data with RSA.
        Cipher rsaEncrypt = Cipher.getInstance("RSA/ECB/OAEPPadding");
        rsaEncrypt.init(Cipher.ENCRYPT_MODE,
                recipient.getPublic(), OAEP_SHA256);
        byte[] encodedDek = dek.getEncoded();
        byte[] wrappedDek;
        try {
            wrappedDek = rsaEncrypt.doFinal(encodedDek);
        } finally {
            Arrays.fill(encodedDek, (byte) 0); // Reduce exposure of this copy.
        }

        // B uses private key to recover DEK.
        Cipher rsaDecrypt = Cipher.getInstance("RSA/ECB/OAEPPadding");
        rsaDecrypt.init(Cipher.DECRYPT_MODE,
                recipient.getPrivate(), OAEP_SHA256);
        byte[] recoveredDekBytes = rsaDecrypt.doFinal(wrappedDek);
        SecretKey recoveredDek;
        try {
            recoveredDek = new SecretKeySpec(recoveredDekBytes, "AES");
        } finally {
            Arrays.fill(recoveredDekBytes, (byte) 0);
        }

        // B decrypts and verifies tag with matching nonce/AAD.
        Cipher aesDecrypt = Cipher.getInstance("AES/GCM/NoPadding");
        aesDecrypt.init(Cipher.DECRYPT_MODE, recoveredDek,
                new GCMParameterSpec(128, nonce));
        aesDecrypt.updateAAD(aad);
        byte[] restored = aesDecrypt.doFinal(ciphertextWithTag);

        System.out.println(new String(restored, StandardCharsets.UTF_8));
        // Production: never log plaintext or secret keys.
    }
}
~~~

**Key points to understand in the example:**

1. RSA-3072 is the recipient's RSA modulus size. It **does not turn** the AES-256 DEK into an RSA key and does not equal 3072 bits of security.
2. OAEP uses **SHA-256 and MGF1/SHA-256 declared explicitly**; the name `RSA/ECB/OAEPPadding` is a JCE transformation naming convention and **does not mean RSA encrypts using AES's ECB mode**.
3. AES-GCM uses a 256-bit DEK, 96-bit nonce, and 128-bit tag. These are **three distinct quantities**.
4. `ciphertextWithTag` holds both ciphertext and tag per JCE API representation; when storing/transmitting, an envelope format is needed so the recipient parses each field accurately.
5. `Arrays.fill(...)` only clears **byte arrays controlled by the application**; the JVM or provider may retain internal copies, so it cannot be viewed as guaranteeing total memory erasure of all key material.
6. `getEncoded()` works with exportable software keys. For DEKs or private keys protected in an HSM/KMS, the application needs the **service's appropriate wrap/unwrap or encrypt/decrypt APIs**.

**Example limitations:** Does not implement PKI to authenticate public keys, rotation workflows, anti-replay, persistence, user permission checks, or HSM configuration. This is a conceptual example. In production systems, prefer vetted protocols and libraries, applying appropriate algorithm policies and hybrid encryption.

## 7. Public Key Authentication: An Unskippable Step

The key distribution model is part of the security protocol. There are two independent questions:

- **Is the key mathematically valid?** Does the public key have valid format and parameters for the algorithm in use?
- **Does the key belong to the right B?** Have source, identity, usage rights, validity, and trust relationships been verified?

For systems using **X.509/PKI** certificates, the validation sequence can include:

1. Establish pre-approved **trust anchors**; never trust a certificate solely because it is self-signed.
2. Validate the certificate chain and intermediate CA signatures per applicable PKI rules.
3. Match recipient identity, hostname/SAN, or identifier as required.
4. Check validity period, key usage (**Key Usage/Extended Key Usage**), and appropriate revocation policy.
5. Verify the key uses the right algorithm type, length, and current status; handle certificate/public-key updates.

With key pinning, fingerprints must come from a **trusted channel**, and the system must have a rollover workflow before an old pin expires. If a partner provides public keys via an API, verify the publishing source, connection authentication, and policy for accepting key changes.

### Public Key Substitution Attack Example

~~~mermaid
sequenceDiagram
    participant A as Sender A
    participant M as Attacker M
    participant B as Recipient B
    B-->>M: B's public key intercepted on distribution channel
    M-->>A: Substituted with M's public key
    A->>M: Ciphertext encrypted for M's public key
    Note over M: Uses M's private key to read content
    M->>B: May forward different data or drop flow
~~~

**The vulnerability lies in public-key authentication**, not in RSA or AES keys being too short. When A properly verifies B's key before encrypting, this simple substitution must be rejected.

## 8. Public/Private Key Lifecycle Management

Asymmetric keys require the same management goals as symmetric keys—confidentiality, integrity, availability, access control, and auditing—with the added specifics of **public key distribution and identity authentication**.

| Stage | Actions Required | Typical Mistakes |
| --- | --- | --- |
| **Generation** | Choose appropriate algorithm, strength, and random source; generate pair within trust boundary | Generating weak private keys, using deprecated algorithms or unsupported configs |
| **Provisioning / publishing** | Bind public key to exact identity, purpose, key ID/version; distribute via authenticated channel | Accepting public keys without checking source or skipping certificate chains |
| **Storage** | Protect private key; manage backups/recovery per policy; publish valid public key | Putting private keys in Git, container images, logs, unprotected backups |
| **Usage** | Restrict Decrypt/Decapsulate permissions, bind tenant and purpose; check business authorization | Allowing applications to decrypt any data or act as decryption oracles via errors |
| **Rotation** | Generate new key pair, authenticate/distribute new public key, maintain reading old ciphertexts when needed | Changing public key before senders update; deleting old private key prematurely |
| **Revocation / disabling** | Block compromised/untrusted keys, update lists and caches per deployment mechanism | Only deleting the public key file while leaving private key/decryption API active |
| **Destruction** | Inventory dependent data, satisfy retention/recovery needs, then dispose of keys/copies | Destroying private key while ciphertexts still need to be read |

### 8.1. Rotating Recipient Keys

Suppose B replaces an old RSA pair with a new pair:

1. Generate the new RSA pair in KMS/HSM or an appropriate governance workflow.
2. Issue/distribute the **new public key** with key ID/version and authentication proof; set when senders begin using it.
3. Senders switch to encrypting new data with the new public key.
4. Recipient retains the old private key only as needed to read historical ciphertexts, if policy still permits.
5. With envelope encryption, **old DEKs** can be unwrapped with the old private key and **rewrapped with the new public key** if process and security permit; AES data need not be re-encrypted if the DEK itself does not change.
6. Test new/old data, backups, unupdated senders, permissions, and logs before retiring the old private key.

**If the old private key was compromised:** An attacker can decrypt old wrapped DEKs they captured. **Rewrapping DEKs with a new key alone does not revoke the attacker's knowledge of old DEKs**, nor recover exfiltrated plaintext. Evaluate rotating DEKs, re-encrypting affected data, and revoking compromised permissions/sessions.

### 8.2. Backup and Recoverability

Losing a private key can render data encrypted to its public key permanently unrecoverable. Define **availability, recovery time, and retention** requirements from the design phase. Private key backups must be protected at a level equivalent to the primary key; whether backups are possible depends on **non-exportable** modes, KMS/HSM, and supported redundancy options. Never silently lower security levels to "recover faster."

## 9. KMS/HSM, Access Control, and Auditing

For asymmetric keys used to unwrap DEKs, KMS/HSM typically helps:

- Generate or import keys per platform capability; keep the **private key** inside the protection boundary, restricting export.
- Provide cryptographic operations such as **Decrypt/Decapsulate** under granted **key ID, algorithm, version, and permissions**.
- Separate **key administration permissions** from **key usage permissions**. An administrator should not automatically be able to view plaintext DEKs or business data.
- Record audit logs for creation, usage, policy changes, disabling, deletion, or key restoration per system capabilities.

### 9.1. Usage Permissions Must Align with Business Authorization

For instance, a Java application stores data for two tenants, A and B. Even if KMS keeps the private key non-exportable, a workload permitted to call `Decrypt` on keys of **both tenants** can become a data exposure point if compromised. Scope keys, workloads, environments, purposes, and enforce access checks at the application tier.

**Valid flow:** Authenticated user → application checks permission to view the record → workload invokes KMS to unwrap DEK within authorized scope → verify AEAD → serve authorized data. Audit logs record key ID, actor/workload, operation, timestamp, decision, and outcome—**never private keys, DEKs, or plaintext**.

### 9.2. Risks Even When Keys Reside in an HSM

**Non-exportable** lowers private-key extraction risk, yet does not stop every attack. If an application can submit arbitrary ciphertexts to a decryption API and observe outputs, that permission can be abused. Enforce least privilege, authenticate request origins, protect services against oracles, apply rate limits where suitable, and alert on anomalous Decrypt patterns.

Furthermore, certificate misconfiguration, substituted public keys, version mismatches, or lost backups can still break confidentiality or availability even without private key material leaking.

## 10. Common Design Decisions

| Scenario | Option to Consider | Points to Verify |
| --- | --- | --- |
| Sending an AES DEK to a recipient with an authenticated RSA public key | **RSA-OAEP** wraps DEK, then AES-GCM for payload | OAEP parameters, key ID, private key permissions, envelope format |
| Encrypting large multi-MB/GB files | **Hybrid encryption** with AEAD | Never encrypt whole files with RSA; manage nonces/tags, chunking, and data limits |
| New network protocol needing session key establishment | **Key agreement / KEM** mechanism per vetted protocol | Peer authentication, KDF, key confirmation, and forward secrecy properties |
| Encrypting for multiple recipients | Separate wrapped DEK per recipient or multi-recipient protocol | Permissions, metadata, recipient list, and access revocation |
| Using ECC with an "Encrypt" API | Choose **HPKE/ECIES or KEM** with suitable spec | Never use ECDSA/Ed25519 to encrypt; never stitch primitives ad hoc |
| Needing message author authentication | Add **digital signatures or sender authentication mechanism** | Public key encryption alone does not verify the sender |
| Requiring multi-year secrecy against quantum risk | Plan crypto agility and evaluate suitable post-quantum mechanisms | RSA/ECDH are not quantum-resistant; check standards, SDKs, KMS, and migration |

## 11. Common Mistakes and How to Avoid Them

| Mistake | Risk | Mitigation |
| --- | --- | --- |
| Accepting a public key over an unauthenticated channel and encrypting immediately | Attacker swaps public key and reads content | Validate certificates/identities/fingerprints from trusted sources |
| Using raw RSA or weak padding | Vulnerable to mathematical structure or oracle attacks | Use safe schemes like RSA-OAEP with proper parameters and error handling |
| Using RSA directly to encrypt long records | Exceeds RSA-OAEP limits, slow, hard to operate | Hybrid encryption: RSA protects DEK, AES-GCM protects payload |
| Assuming public-key encryption authenticates the sender | Anyone with the public key can create a ciphertext | Add signatures or sender authentication protocol |
| Using an old public key after revocation | Continuing to encrypt for an untrusted key | Track key ID/version, validity, status, and update distribution |
| Storing private keys in repositories or container images | Loss of confidentiality affecting bulk data | Protect with KMS/HSM or secure vault; rotate upon leak |
| Granting every workload Decrypt permission | One compromised account can decrypt broadly | Least privilege, tenant isolation, and business authorization |
| Mismanaging AES-GCM nonces/AAD | Breaks confidentiality/integrity or misbinds records | Unique nonce per DEK, bind and validate AAD |
| Deleting old private key immediately after rotation | Historical data cannot be decrypted | Migration, backups, access tests before destruction |
| Only rewrapping after an old private key leaks | Old DEK may already be captured or decryptable from old envelopes | Evaluate replacing DEKs, re-encrypting data, and incident scope |
| Logging raw DEKs or plaintext in audit logs | Logs become an exposed secret store | Log only IDs, actions, objects, and necessary outcomes |
| Assuming RSA-OAEP automatically provides forward secrecy | Future private key compromise can decrypt captured older ciphertexts | Use key-establishment protocols with desired properties; manage key lifecycle |

## 12. Checklist for Reviewing Public Key Encryption

When reviewing a system, answer:

1. **Purpose:** Is the system encrypting data, wrapping a DEK, authenticating via signature, or performing key agreement? Was the right primitive chosen?
2. **Recipient:** Is the public key verified to belong to the exact recipient, for the exact purpose, and still valid?
3. **Algorithm:** Is RSA-OAEP/HPKE/KEM or an approved scheme used with appropriate parameters and libraries?
4. **Key size:** Does the RSA/ECC key strength satisfy protection lifetime, policy, and current risks?
5. **Data:** Is hybrid encryption used for large payloads, with appropriate AEAD and random DEKs?
6. **Integrity:** Are nonces/tags/AAD properly managed and verified before returning plaintext? Is anti-replay enforced if business logic needs it?
7. **Private key:** Where is the secret key stored, is it exposed to logs/dumps/code, and who has usage and recovery permissions?
8. **Access control:** Are KMS/HSM decryption permissions and application data-read permissions scoped by tenant, workload, and purpose?
9. **Versioning:** Does the envelope contain sufficient key ID/version, algorithm, parameters, and metadata to decrypt older ciphertexts after rotation?
10. **Incident and destruction:** Are plans in place for public key substitution or private key compromise/loss; have migration, backups, and auditing been tested?

## 13. Key Takeaways

- **Public key encryption** uses the **recipient's public key to encrypt** and the **corresponding private key to decrypt**. Both private-key secrecy and **public-key authentication** are essential.
- **Encryption does not prove sender identity**; digital signatures or sender authentication mechanisms address that goal.
- **RSA-OAEP** is suited for protecting small data such as DEKs. For bulk data, prefer **hybrid encryption**: asymmetric protection for the DEK, **AEAD such as AES-GCM** for content.
- **ECC/DH/KEM** are distinct mechanisms from RSA-OAEP; choose the right protocol and KDF, and never confuse signing keys with encryption keys.
- **KMS/HSM, least privilege, key ID/version, auditing, rotation, revocation, and destruction** keep systems safe throughout the key lifecycle.
- **Increasing RSA or AES key length will not fix** distributing wrong public keys, leaking private keys, overly broad permissions, nonce reuse, or deleting keys that still have dependent data.

When designing public key encryption, the first question should be: **"Have I authenticated the recipient's exact public key, and if the private key leaks or is lost, which ciphertexts, DEKs, and services will be affected?"** The answer leads to proper design for encryption, key distribution, access control, and recovery.
