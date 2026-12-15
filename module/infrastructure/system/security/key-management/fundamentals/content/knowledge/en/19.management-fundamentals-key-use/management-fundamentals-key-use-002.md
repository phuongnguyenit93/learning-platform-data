# Encryption key used only to encrypt — Restricting purpose and usage permissions of encryption keys

## 1. What does "encryption key used only to encrypt" mean?

**Encryption key used only to encrypt** is a design principle in which **a key is provisioned strictly for encryption**, and **the subject performing write/encryption operations does not implicitly gain permissions to decrypt, sign, wrap keys, derive keys, or modify administrative policies**. This phrase must be interpreted across **algorithm type, key attributes, principal permissions, and enforcement boundaries** to avoid confusion.

For example, a data ingestion service (*ingestion writer*) only needs to **encrypt** records before storage. An authorized auditing or reading service (*authorized reader*) is the one permitted to **decrypt**. Restricting the writer to the `Encrypt` operation limits the blast radius if the writer's credentials are compromised.

**However, for symmetric AES keys, the exact same key can cryptographically perform both encryption and decryption.** Therefore, an "encrypt-only AES key" is usually a **usage policy enforced by KMS/HSM/API/IAM**, **not** a mathematical property of AES that stops someone holding the **raw key bytes** from decrypting.

With **asymmetric cryptography**, an alternative design uses the **recipient's public key to encrypt** and the **private key to decrypt**. Anyone holding the public key can produce ciphertext but cannot decrypt with that public key under the security assumptions of a proper scheme. However, **the public key must be authenticated to the right recipient**, and public-key encryption alone does not authenticate the sender's identity.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this topic belongs to the **Key use** chapter and connects with the full lifecycle of **generation, provisioning, storage, use, rotation, revocation, and destruction**, alongside AES-GCM, RSA-OAEP, ECDH/HPKE, digital signatures, KMS/HSM, envelope encryption, IAM, dual control, and auditing.

> **Core principle:** **Separating `Encrypt` from `Decrypt` permissions is an access control.** It holds only when the subject cannot extract the raw key, invoke decryption via another path, modify policies, or reuse broader credentials.

### Learning objectives

After this lesson, learners can:

1. Distinguish **key purpose**, **key usage**, **operation authorization**, and **the mathematical capabilities of a key**.
2. Explain **why AES encrypt-only requires enforcement**, whereas public/private encryption separates roles using two distinct key materials.
3. Design an encrypt-only writer and controlled-decrypt reader architecture combining KMS/HSM and encrypted data.
4. Correctly apply **AES-GCM, nonces, AAD, and authentication tags** during implementation.
5. Separate **DEKs** from **KEKs**, distinguishing `Encrypt/Decrypt` from `Wrap/Unwrap`.
6. Avoid reusing encryption keys improperly for **HMAC, digital signing, ECDH, or key derivation**.
7. Build policies, audits, negative tests, and rotation/incident response procedures.

## 2. Three different meanings of "encrypt-only"

| Interpretation | Example | Accurate understanding |
| --- | --- | --- |
| **Key purpose**: dedicated strictly to data encryption | DEK classified as `DATA_ENCRYPTION` | Do not reuse raw material for HMAC, signing, or out-of-policy key wrapping |
| **Permission**: principal may only call `Encrypt` | `ingest-service` has KMS `Encrypt`, not `Decrypt` | **The same key** may still be decrypted by a separate authorized reader principal |
| **Key attribute / cryptographic role** | PKCS#11 secret key with `CKA_ENCRYPT=true`, `CKA_DECRYPT=false` | The token can block the operation; if raw key leaks, attribute constraints do not protect the copy |
| **Public-key encryption** | RSA-OAEP public key encrypts, private key decrypts | Separation relies on **two key components**, though trust, padding, and scope still require checks |
| **Write-only business workflow** | Pipeline only receives and encrypts data | Does not imply the key itself supports only one operation; data permissions and IAM still need controls |

**Calling something "encrypt-only" without specifying which layer enforces it is insufficient for a security evaluation.**

### A very useful litmus test

**If an attacker obtains all credentials and permissions of the writer service, can they read back historical plaintext?**

- If the writer can only `Encrypt` using an **authenticated public key** and holds no private key, decryption with the public key is infeasible under a proper scheme.
- If the writer can only invoke **KMS Encrypt**, cannot invoke `Decrypt`, cannot obtain a plaintext DEK, and cannot modify policies, the permission boundary can protect historical data.
- If the writer holds a **raw AES key in-process**, an attacker can use that key to decrypt captured ciphertexts, even if the service interface only exposes an `encrypt()` method.

This evaluates the **real boundary**, not just role or class names.

## 3. Key purpose differs from key operation

**Key purpose** answers: *Which asset class and protocol was this key created and approved to protect?*

**Key operation** answers: *Which operations may a specific principal invoke on that key?*

An AES-GCM DEK may have purpose `INVOICE_DATA_ENCRYPTION`, with operations governed separately:

~~~text
Key resource: billing-dek-v7
Purpose: encrypt invoice data at rest
Algorithm: AES-256-GCM

Writer:
    Encrypt = ALLOW
    Decrypt = DENY
    ChangePolicy = DENY
    ExportRaw = DENY

Approved reader:
    Encrypt = DENY or restricted by duty
    Decrypt = ALLOW per tenant/data scope
    ChangePolicy = DENY

Key custodian:
    Activate/Rotate per workflow
    Business data Encrypt/Decrypt = not granted by default
~~~

**The listing above is a conceptual policy**, not live configuration for any specific cloud KMS. In practice, **some KMS services do not run AES-GCM directly on application-held DEKs**; permissions must be enforced wherever operations execute.

### Two check questions

1. **Can an encryption key be used to decrypt?** For a **symmetric AES key**, mathematically yes. Operational execution can be restricted by a device/API.
2. **Should an encryption key be used for digital signatures?** Typically **no**; digital signing and encryption have different purposes, algorithms, evidence requirements, and lifecycles. Use a dedicated key per protocol.

## 4. Practical pattern: encrypt-only writer, decryption-capable reader

A data-at-rest architecture can separate the **write path** from the **confidential read path**.

~~~mermaid
flowchart TD
    Producer[Data source] --> Writer[Ingestion writer]
    Writer --> WP[Policy: Encrypt only]
    WP --> Crypto[KMS/HSM or encryption gateway]
    Crypto --> DB[(Ciphertext + key metadata)]
    DB --> Reader[Authorized reader]
    Reader --> RP[Policy: Scoped Decrypt]
    RP --> Crypto
    RP --> Audit[Business and key-access audit]
    WP --> Audit
    Crypto --> Audit
    Bad[Compromised writer] --> WP
    WP -->|Decrypt denied| Deny[No historical plaintext via KMS]
~~~

### What separation achieves

- Compromised writer credentials **do not directly provide a KMS `Decrypt` path**.
- Flaws in the ingest service are harder to turn directly into **stored data exfiltration** via key APIs.
- Data reading can require separate authentication, tenant authorization, business approval, and auditing.
- Tasks like **key rotation, IAM modification, or key destruction** are separated from both writer and reader.

### What separation does not automatically achieve

- A compromised writer can **write forged data** or encrypt malicious payloads.
- If the writer sees **new plaintext before encryption**, an attacker can read that content at ingestion time.
- If the service retains a **raw AES key or DEK in RAM**, an attacker can extract the key and use it outside the API.
- If the writer can alter IAM, key policies, grants, or the decryption service's code, controls can be bypassed.
- If an attacker obtains copies of plaintext/ciphertext elsewhere, an encrypt-only boundary does not eliminate that exposure.

**Encrypt-only reduces privilege by duty; it does not mean data passing through the writer is secret from the writer.**

## 5. Symmetric AES keys: the same material can encrypt and decrypt

With **AES**, the secret key is the exact same bit string used by both the **encryption and decryption** algorithms. Under an AEAD mode like AES-GCM:

~~~text
(ciphertext, tag) = AES-GCM-Encrypt(K, nonce, AAD, plaintext)
plaintext = AES-GCM-Decrypt-Verify(K, nonce, AAD, ciphertext, tag)
~~~

**The exact same K** operates in both directions. Policies can forbid a principal from calling `Decrypt`, yet if that principal knows raw K, they can pass those bytes into another AES library to decrypt.

### 5.1. Enforcing permissions at the right layer

| Where the key is held | How is encrypt-only enforced? | Risk |
| --- | --- | --- |
| **Managed KMS** holds material | IAM/key policy grants writer `Encrypt` only, not `Decrypt` | Role might self-escalate or use an alternate API |
| **HSM/PKCS#11** holds material | Key usage attributes and token role/session/policy | Token policy or admin rights could be abused |
| **Encryption service** holds raw key | Gateway exposes Encrypt only + IAM/host isolation | If service is compromised, raw key may be extracted |
| **JVM app holds raw/extractable `SecretKey`** | Interface/code convention only | Not a strong security boundary against process compromise |
| **Client encrypts locally with raw DEK** | External permissions can restrict key issuance | Once DEK is issued, KMS cannot control offline usage |

### 5.2. Key usage attributes have no effect outside the boundary

In a PKCS#11 token, a key can be configured with **`CKA_ENCRYPT=true` and `CKA_DECRYPT=false`**. When the token enforces policy properly, it rejects decrypt calls using that key object.

However, if **raw key material** was exported or ever existed externally, token attributes **cannot prevent** another program from decrypting with those raw bytes. Therefore, combine **non-exportability, key generation provenance, IAM, backup controls, and auditing**.

### 5.3. Do not place an AES key on the client if decryption must be prevented

A mobile app or browser given a **raw AES key** can decrypt any accessible ciphertext encrypted under it, regardless of whether the UI only exposes an Encrypt button. When **senders must encrypt without being able to decrypt submitted data**, a **public-key encryption** model is usually more appropriate.

## 6. Asymmetric: public key encrypts, private key decrypts

Under a proper **public-key encryption** scheme, the sender uses the **recipient's public key** to encrypt or encapsulate a secret; the recipient uses the **corresponding private key** to decrypt or decapsulate.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant PKI as Trusted public key source
    participant R as Recipient private-key boundary
    S->>PKI: Fetch recipient public key/certificate
    PKI-->>S: Public key + trust evidence
    S->>S: Verify identity, key usage, algorithm
    S->>S: Encrypt or encapsulate using public key
    S->>R: Ciphertext + authenticated metadata per protocol
    R->>R: Private key Decrypt/Decapsulate
    R-->>R: Decrypt data per policy
~~~

### Example

A submission form can use the **intake department's public encryption key** to build an encrypted package. The sender holds only the public key and **cannot use it to decrypt** under the chosen scheme; only the recipient with the private key can read it.

**Still, the sender usually knows the plaintext they are entering.** "No permission to decrypt" does not mean they are ignorant of what they just sent.

### Requirements to avoid encrypting for an attacker

- The public key must be bound to the **exact recipient identity**.
- Verify the certificate chain/trust, key fingerprint, key usage, and status where applicable.
- Never fetch an unauthenticated public key from an attacker-controlled HTTP endpoint.
- Encryption must use **standard padding/KEM and parameters**, never "homegrown RSA."
- If **sender authentication** or anti-replay is required, add digital signatures, session/protocol authentication, and appropriate sequence policies.

**Public-key encryption alone does not prove who sent a ciphertext.** Anyone holding the public key can encrypt.

## 7. RSA-OAEP, HPKE, and hybrid encryption

### 7.1. RSA-OAEP

**RSA-OAEP** is an asymmetric encryption padding/scheme intended for **short messages** such as a content encryption key. Its maximum input size is bounded by modulus size and hash length.

For instance, with RSA-3072 and SHA-256, the maximum OAEP plaintext length is:

~~~text
k - 2*hLen - 2
= 384 - 2*32 - 2
= 318 bytes
~~~

Thus, **do not use RSA-OAEP directly to encrypt large files or entire databases**. Instead, use a **hybrid design**: the public-key scheme protects a DEK, and the DEK encrypts data via AES-GCM.

### 7.2. HPKE and KEM mechanisms

**HPKE (Hybrid Public Key Encryption)** combines a KEM, KDF, and AEAD across defined suites. A sender encrypts to a recipient public key; the recipient uses their private key to recover the secret and decrypt the payload.

Key point: use **standard libraries and protocols**, paying attention to suite, context, identity binding, authenticated mode if needed, and key validation. Do not ad-hoc combine ECDH + HKDF + AES-GCM and call it HPKE.

### 7.3. Forward secrecy does not happen automatically

When encrypting under a **recipient's static public key**, if the corresponding private key is compromised in the future and an attacker has stored historical ciphertexts, they may be able to decrypt past traffic depending on the scheme. **Sender encrypt-only does not automatically provide forward secrecy.**

Forward secrecy requires a **key agreement protocol with ephemeral secrets** and proper erasure/management of those secrets, such as modern transport protocols engineered for that goal.

## 8. "Encrypt-only" does not mean "integrity is optional"

An encryption key intended for data encryption should be used with **a scheme providing appropriate integrity/authenticity protection**. Hiding plaintext without detecting ciphertext tampering can cause systems to accept modified data.

### Prefer AEAD

**AES-GCM** combines encryption with authentication tag verification. The algorithm uses a single key for the complete AEAD construction; this **does not mean the AES key is being used as an independent HMAC key**.

~~~text
Encrypt:
    (ciphertext, tag) = AEAD.Encrypt(K_enc, nonce, AAD, plaintext)

Decrypt:
    plaintext = AEAD.DecryptAndVerify(K_enc, nonce, AAD, ciphertext, tag)
    if tag invalid -> reject
~~~

### Authenticated encryption is not a digital signature

An AEAD tag proves the data **was produced by a party knowing the same symmetric key** within the scheme's security model. It does not provide **non-repudiation** or signer identity like an asymmetric digital signature.

If multiple services hold the same raw AES key, any service knowing that key can forge a new ciphertext/tag; the application must not treat the tag as a signature from one specific service without separate identity controls.

## 9. Nonces, IVs, and AES-GCM usage limits

With AES-GCM, **a nonce must never repeat under the same key**. The nonce does not have to be secret; the critical requirement is **never reusing a (key, nonce) pair** across distinct encryptions.

### 9.1. 96-bit nonces

A 96-bit nonce is the standard size for GCM. Options include:

- **Counter/sequence** with collision-free allocation across writers, nodes, regions, and restores.
- **96-bit random nonce** from a CSPRNG governed by usage quotas and collision probability analysis.
- Allocation strategies defined by the protocol/library.

Random nonces **do not guarantee zero collisions**. With high encryption volumes under one key, evaluate the **birthday bound**, usage limits, and rotation plans.

### 9.2. An encrypt-only service can still break GCM

A service granted only `Encrypt` that uses a **fixed nonce `000...0`** under the same AES key can destroy confidentiality and integrity even without decrypt permissions.

**IAM does not substitute for proper algorithm usage.** Beyond permissions, the system must enforce **nonce generation, AAD, key rotation, and testing**.

### 9.3. Do not reuse key/nonce on retries

Retrying **sending the exact same immutable ciphertext** already produced differs from **encrypting a different plaintext with the same nonce**. Systems must handle idempotency properly—never "derive a nonce from a request ID" if request IDs can repeat or metadata can change.

### 9.4. AAD binds context

AAD can include **tenant, record ID, schema version, key version, and business domain** in canonical encoding. The decrypting side must supply **the exact AAD** used during encryption to verify the tag.

AAD is **not encrypted**, so never place sensitive plaintext in AAD unless policy permits that data to appear as metadata.

## 10. Key-use policy: operations that must be separated

Do not grant every operation to a single principal simply because all APIs reside in the same KMS/HSM.

| Operation | Purpose | Principal that may be granted |
| --- | --- | --- |
| `Encrypt` | Create new ciphertext | Authenticated writer |
| `Decrypt` | Decrypt old or new data | Reader with controlled data scope |
| `GenerateDataKey` | Request a new DEK, possibly receiving plaintext DEK | Encryption service whose threat model accepts raw DEK |
| `GenerateDataKeyWithoutPlaintext` or equivalent | Create DEK in protected form | Workflows needing handle/wrapped keys, provider-dependent |
| `Wrap` | Protect a key with a KEK | Key-management gateway |
| `Unwrap` | Recover a wrapped key | Authorized reader/recovery |
| `Sign` | Create a digital signature | Signing service per business approval |
| `Verify` | Verify a signature | Verifier using public key |
| `GenerateMac`/`VerifyMac` | Create/verify HMAC | Protocol-appropriate workload, scoped secret |
| `DeriveKey` | Derive subkeys per KDF/context | Protocol or key-schedule service |
| `Export`, `Import` | Move key material across boundaries | Approved custodian/workflow |
| `Rotate`, `Disable`, `Destroy` | Lifecycle administration | Admin role with appropriate approval |
| `ChangePolicy`, `CreateGrant` | Modify permissions and trust boundaries | Monitored security/control plane |

**Operation names are conceptual**; actual APIs, key usage classifications, and permission granularity differ by provider. Some managed KMS services only define an **`ENCRYPT_DECRYPT`** key type, leaving **separate IAM policies** to decide which principal can call which operation.

### Granting the right API alone is not enough

A principal denied `Decrypt` may still have exposure paths if allowed to:

- `Export` raw keys or access key backups.
- Call `GenerateDataKey` and receive plaintext keys reused across multiple records.
- Edit policies, create grants, or alter IAM trust.
- Read process memory of a gateway holding DEKs.
- Call another service with decrypt permissions that lacks business authorization.

Therefore, policies must evaluate **combined direct and indirect permissions**.

## 11. PKCS#11 and HSM: binding allowed operations to key objects

**PKCS#11** is a common HSM/token interface allowing operation restrictions via object attributes and device-supported mechanisms.

### Relevant attributes

| Attribute | Conceptual meaning |
| --- | --- |
| `CKA_ENCRYPT` | Allows using the key object to encrypt via token |
| `CKA_DECRYPT` | Allows using the key object to decrypt via token |
| `CKA_SIGN` | Allows signing where key/algorithm supports it |
| `CKA_VERIFY` | Allows verification where appropriate |
| `CKA_WRAP` | Allows wrapping another key |
| `CKA_UNWRAP` | Allows unwrapping a key |
| `CKA_DERIVE` | Allows key derivation |
| `CKA_SENSITIVE` | Restricts querying sensitive values |
| `CKA_EXTRACTABLE` | Controls ability to export/wrap key material |
| `CKA_ID`/`CKA_LABEL` | Object identification/lookup, not a full authorization policy |

### A logical configuration

~~~text
AES encryption key object in HSM:
    CKA_ENCRYPT = true
    CKA_DECRYPT = false
    CKA_WRAP = false
    CKA_UNWRAP = false
    CKA_SIGN = false
    CKA_EXTRACTABLE = false

Reader requiring decrypt:
    Uses a separate key object / principal / policy
    per the token's supported design.
~~~

**This is a conceptual example**, not a configuration applicable verbatim to every HSM. Tokens have specific rules on object creation, copying, attribute mutability, and separating key objects/material.

### Important note on the same AES key

If a key object has only `CKA_ENCRYPT=true` and `CKA_DECRYPT=false`, the token may block a reader from decrypting with **that exact object**. When data must be read back, the design must include an **authorized decryption path** from the start: appropriate object/policy setup, an authorized decrypt service, or a public-key/hybrid architecture.

**Do not clone raw AES material manually** to create a "decrypt object" and leak the secret unless the device and policy support an internal mechanism with equivalent assurances. Design around HSM capabilities and non-exportable goals.

### Non-exportability is an additional requirement

`CKA_ENCRYPT=true` only states an operation is permitted; it **does not prove the raw key cannot be exported**. Verify `CKA_EXTRACTABLE`, `CKA_SENSITIVE`, provenance, wrapping mechanisms, and device policies.

## 12. Managed KMS: ENCRYPT_DECRYPT key usage does not grant every principal Decrypt

Many managed KMS services provide a key resource for symmetric encryption/decryption. At the key management layer, it may be categorized as a **symmetric encryption key**, **encryption/decryption key**, or **`ENCRYPT_DECRYPT`** key usage.

That **does not mean** a service allowed to call `Encrypt` is implicitly allowed to call `Decrypt`.

### Hypothetical model

~~~yaml
# ILLUSTRATIVE POLICY, not actual cloud provider IAM syntax.
keyId: "billing-kek-v4"
keyPurpose: "DATA_KEY_PROTECTION"
materialOrigin: "KMS_GENERATED"
keyState: "ACTIVE"
policies:
  - principal: "billing-ingest-prod"
    allowOperations: ["Encrypt"]
    denyOperations: ["Decrypt", "Export", "ChangePolicy", "CreateGrant"]
  - principal: "billing-reader-prod"
    allowOperations: ["Decrypt"]
    denyOperations: ["Export", "ChangePolicy", "CreateGrant"]
  - principal: "billing-key-admin"
    allowOperations: ["Describe", "RequestRotation"]
    denyOperations: ["Encrypt", "Decrypt", "Export"]
securityControls:
  policyChangesRequireIndependentApproval: true
  auditAllKeyUse: true
  enforceTenantScopeInApplication: true
~~~

**Use this diagram solely to understand permission separation.** A KMS may support different operations and conditions; write policies in exact provider syntax, verify deny boundaries, key policies, resource/role trust, and test real API calls.

### KMS usually does not know business record access permissions

KMS may know a role can call `Decrypt` on a KEK, without necessarily knowing **which tenant's invoices that role may read**. The application must enforce **user identity, data ownership, tenant scope, record authorization, and AAD/encryption context**.

An encrypt-only key **does not replace data authorization**.

## 13. Envelope encryption: DEK encrypts data, KEK protects DEK

In **envelope encryption**:

- **DEK** (*Data Encryption Key*) directly encrypts plaintext, e.g., with **AES-GCM**.
- **KEK** (*Key Encryption Key*) wraps/unwraps the DEK, typically protected inside KMS/HSM.

~~~mermaid
flowchart LR
    Data[Plaintext record] --> Enc[AES-GCM Encrypt with DEK]
    DEK[Random DEK] --> Enc
    Enc --> Store[(Ciphertext, nonce, tag, AAD profile)]
    DEK --> Wrap[Wrap DEK]
    KEK[KEK in KMS/HSM] --> Wrap
    Wrap --> Store
    Store --> Reader[Authorized reader]
    Reader --> Unwrap[KMS/HSM Unwrap DEK per policy]
    Unwrap --> Dec[AES-GCM Decrypt + verify tag]
    Dec --> Output[Authorized plaintext returned]
~~~

### Distinguishing operations in envelope encryption

| Key | Purpose | Proper operation | Avoid mixing |
| --- | --- | --- | --- |
| **DEK** | Encrypt/decrypt data ciphertext | AES-GCM Encrypt/Decrypt within permitted boundary and principal | Do not reuse raw key for HMAC/signing or wrapping other DEKs |
| **KEK** | Protect DEKs | Wrap/Unwrap or equivalent provider API | Do not use as a shared DEK across all records |
| **Signing key** | Sign documents/ciphertexts/manifests per policy | Sign | Do not reuse same material as DEK/KEK |
| **HMAC key** | Authenticate messages | Generate/Verify MAC | Do not reuse raw DEK directly |
| **Agreement key** | Establish shared secret | ECDH/Derive per protocol | Do not reuse arbitrarily as signing or storage DEK |

### Why can "writer only Encrypts" be misleading in envelope encryption?

If a writer calls `GenerateDataKey` and receives a **raw plaintext DEK** in the JVM to perform AES-GCM encryption, it **can cryptographically decrypt other ciphertexts using that same DEK** if it obtains the ciphertexts and key bytes.

Here, a **KMS Encrypt-only** policy on the KEK **does not prevent** the writer from decrypting offline with the raw DEK KMS returned.

For a stronger boundary, consider:

- **Encrypting directly inside KMS/HSM or an encryption gateway** without handing raw DEKs to the writer, where API/payload/cost allow.
- **Per-object DEKs**, limiting lifetime and access paths to constrain exposure if a DEK leaks.
- **Public-key/hybrid encryption**, where the writer holds only the public key and the private key sits at the reader boundary.
- Separating a **key handling service** from the writer and blocking access to key material, memory, and unintended APIs.

**Choose based on your threat model** rather than treating temporary in-app DEKs as always wrong or always safe.

## 14. When is public-key write-only needed instead of symmetric KMS policy?

Some use cases require **senders to have no ability to decrypt historical plaintext even if compromised after sending**.

### Use case: submitting data to an auditing unit

The receiving unit maintains a **private decryption key inside an HSM**. Ingestion endpoints hold only the **authenticated public key** to produce encrypted reports. If an ingest endpoint is compromised, the attacker lacks the private key to decrypt previously stored encrypted reports.

### Required conditions

- The public key comes from a **trusted source**.
- Use proper RSA-OAEP/hybrid or HPKE schemes, never "raw RSA."
- Ciphertext is bound to **recipient ID, context, and version** per protocol.
- Policies exist to **rotate the private decryption key while preserving historical decryption**.
- Separate sender authentication/anti-replay may be needed.
- The ingest point does not retain plaintext unnecessarily and is not allowed to call a decryption oracle.

### Boundaries can still be bypassed

If the ingest service is allowed to call a **`Decrypt` API on its behalf** through another service, an attacker can still query the data. Separating public/private keys is only **one layer**; indirect paths must be blocked and business authorization enforced.

## 15. Java 11+: demo separating encrypt and decrypt paths with AES-GCM

The following example illustrates **two logical roles**:

- `EncryptionWriter` exposes only `encrypt()`.
- `AuthorizedReader` exposes only `decrypt()`.
- **Cryptographically**, the same AES key is used in both directions, passed to two objects at the demo layer to show the difference between **interface and enforcement**.
- AAD binds `tenantId`, `recordId`, and `keyVersion`.
- A negative test shows tampered metadata causes the **GCM tag to fail**.

**Warning:** The code runs inside **the same JVM**, so it creates no real separation of duties against an adversary compromising the process. Production must move the boundary to **KMS/HSM/an encryption service** with enforced IAM and protected key material.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class EncryptOnlyKeyUseDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int GCM_NONCE_BYTES = 12;
    private static final int GCM_TAG_BITS = 128;

    static final class Envelope {
        final String tenantId;
        final String recordId;
        final String keyVersion;
        final byte[] nonce;
        final byte[] ciphertextAndTag;

        Envelope(String tenantId, String recordId, String keyVersion,
                 byte[] nonce, byte[] ciphertextAndTag) {
            this.tenantId = tenantId;
            this.recordId = recordId;
            this.keyVersion = keyVersion;
            this.nonce = nonce.clone();
            this.ciphertextAndTag = ciphertextAndTag.clone();
        }
    }

    // Length-prefix encoding: prevents ambiguity like "ab"+"c" / "a"+"bc".
    static void writeField(DataOutputStream out, String text)
            throws java.io.IOException {
        byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);
        out.writeInt(utf8.length);
        out.write(utf8);
    }

    static byte[] aad(String tenant, String record, String version)
            throws java.io.IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);
        writeField(out, "invoice-data-aead/v1");
        writeField(out, tenant);
        writeField(out, record);
        writeField(out, version);
        out.flush();
        return bytes.toByteArray();
    }

    static SecretKey newAes256Key() throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    // Writer path exposes only the Encrypt operation in its public API.
    static final class EncryptionWriter {
        private final SecretKey key;
        private final String keyVersion;

        EncryptionWriter(SecretKey key, String keyVersion) {
            this.key = key;
            this.keyVersion = keyVersion;
        }

        Envelope encrypt(String tenantId, String recordId, byte[] data)
                throws Exception {
            byte[] nonce = new byte[GCM_NONCE_BYTES];
            RNG.nextBytes(nonce);

            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE, key,
                    new GCMParameterSpec(GCM_TAG_BITS, nonce));
            cipher.updateAAD(aad(tenantId, recordId, keyVersion));
            byte[] encrypted = cipher.doFinal(data);

            return new Envelope(tenantId, recordId,
                    keyVersion, nonce, encrypted);
        }
    }

    // Reader path exposes only the Decrypt operation in its public API.
    static final class AuthorizedReader {
        private final SecretKey key;

        AuthorizedReader(SecretKey key) {
            this.key = key;
        }

        byte[] decrypt(Envelope envelope) throws Exception {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE, key,
                    new GCMParameterSpec(GCM_TAG_BITS, envelope.nonce));
            cipher.updateAAD(aad(envelope.tenantId,
                    envelope.recordId, envelope.keyVersion));
            // GCM tag is verified inside doFinal().
            return cipher.doFinal(envelope.ciphertextAndTag);
        }
    }

    public static void main(String[] args) throws Exception {
        SecretKey aes = newAes256Key();

        EncryptionWriter writer = new EncryptionWriter(aes, "dek-v1");
        AuthorizedReader reader = new AuthorizedReader(aes);

        byte[] plain = "invoice-data-for-training"
                .getBytes(StandardCharsets.UTF_8);

        Envelope stored = writer.encrypt("tenant-a", "invoice-1", plain);
        byte[] restored = reader.decrypt(stored);

        System.out.println("Encryption succeeded: "
                + (stored.ciphertextAndTag.length > 0));
        System.out.println("Authorized read matches: "
                + java.security.MessageDigest.isEqual(plain, restored));

        Envelope tamperedTenant = new Envelope(
                "tenant-b", stored.recordId, stored.keyVersion,
                stored.nonce, stored.ciphertextAndTag);

        try {
            reader.decrypt(tamperedTenant);
            throw new AssertionError("Wrong AAD must be rejected");
        } catch (AEADBadTagException expected) {
            System.out.println("Wrong tenant AAD: rejected");
        }

        // Demo never prints raw key, plaintext, or ciphertext.
        // Production: KMS/HSM, key ID, IAM, key inventory, audit, rotation.
    }
}
~~~

**Illustrative output:**

~~~text
Encryption succeeded: true
Authorized read matches: true
Wrong tenant AAD: rejected
~~~

### What the demo shows

1. Code can be organized around **the operations granted to each role**.
2. **AES still requires the same key material for decryption** algorithmically.
3. The **GCM tag** detects modified AAD metadata.
4. A **fresh nonce** is generated per encryption in the example.
5. No raw key printing is needed to verify functionality.

### What the demo does not guarantee

- No **KMS-backed key isolation**: both writer and reader hold references to the same raw key in one JVM.
- `private final SecretKey` and omitting `decrypt()` in the writer class **are no barrier to an attacker controlling the JVM or reading memory**.
- No tenant authorization beyond AAD, cluster-wide nonce guarantees, idempotency, DB transactions, or auditing.
- Random 96-bit nonces **do not strictly eliminate collision risk**; production must evaluate key usage bounds.
- `MessageDigest.isEqual` on two test plaintexts **does not prove** RNG security or private-key protection.
- No `KEK`, wrapped DEK, or KMS key version lookup yet.
- No key rotation, cache clearing, restore/DR, or incident workflow.

**The value of the example lies in separating interfaces and semantics; the security boundary must be engineered in real infrastructure.**

## 16. Java 11+: public-key encrypt-only with RSA-OAEP

When the requirement is **senders must not hold the private decryption key**, public-key encryption demonstrates clearer separation.

The Java example below uses **RSA-OAEP with SHA-256/MGF1-SHA-256** to encrypt a **short** piece of data using a public key, so only the recipient holding the private key can decrypt. The demo generates the key pair in one JVM for ease of execution; in production, the private key must stay inside the **recipient boundary** and never be sent to the sender.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.spec.MGF1ParameterSpec;
import javax.crypto.Cipher;
import javax.crypto.spec.OAEPParameterSpec;
import javax.crypto.spec.PSource;

public final class RsaPublicEncryptOnlyDemo {

    public static void main(String[] args) throws Exception {
        SecureRandom rng = new SecureRandom();

        // Only simulating provisioning at the recipient.
        KeyPairGenerator kg = KeyPairGenerator.getInstance("RSA");
        kg.initialize(3072, rng);
        KeyPair recipient = kg.generateKeyPair();

        OAEPParameterSpec oaep = new OAEPParameterSpec(
                "SHA-256", "MGF1", MGF1ParameterSpec.SHA256,
                PSource.PSpecified.DEFAULT);

        byte[] shortSecret = "training-demo-key"
                .getBytes(StandardCharsets.UTF_8);

        // Sender ONLY needs the recipient's trusted public key.
        Cipher senderCipher = Cipher.getInstance("RSA/ECB/OAEPPadding");
        senderCipher.init(Cipher.ENCRYPT_MODE,
                recipient.getPublic(), oaep, rng);
        byte[] encrypted = senderCipher.doFinal(shortSecret);

        // Recipient uses private key; private key is never sent to sender.
        Cipher recipientCipher = Cipher.getInstance("RSA/ECB/OAEPPadding");
        recipientCipher.init(Cipher.DECRYPT_MODE,
                recipient.getPrivate(), oaep);
        byte[] recovered = recipientCipher.doFinal(encrypted);

        System.out.println("Ciphertext created: " + (encrypted.length > 0));
        System.out.println("Recipient decrypted: "
                + java.security.MessageDigest.isEqual(
                        shortSecret, recovered));

        // Never print private key or plaintext.
        // Production: verify recipient public key/cert fingerprint,
        // KMS/HSM private key, hybrid encryption, IAM, and audit.
    }
}
~~~

**Illustrative output:**

~~~text
Ciphertext created: true
Recipient decrypted: true
~~~

### Important limitations

- **RSA-OAEP is only for short payloads**; typically used to wrap a DEK, which then encrypts data via AES-GCM. Never use RSA directly on large files.
- The provider must support exact `RSA/ECB/OAEPPadding` and **OAEPParameterSpec**; `ECB` in the transformation string is a JCA identifier convention, not AES-ECB-like behavior.
- Generating **public/private keys in one process** demonstrates only the algorithm, not true sender/recipient isolation.
- **Sender authentication and replay protection are not provided** by RSA-OAEP itself.
- Must verify the **exact recipient public key** via approved certificate/trust/fingerprint.
- The private decryption key may require HSM/KMS custody, key-usage restrictions, rotation, and backup.
- Do not reuse **the same RSA key pair** for both RSA-OAEP encryption and digital signatures without dedicated protocol design, policy, and analysis; **separate key pairs by purpose**.

## 17. Separating encryption keys from signing, MAC, and agreement keys

A common mistake is taking one secret or one asymmetric key pair and reusing it across multiple functions simply because the library allows it.

| Purpose | Appropriate key | Why not share indiscriminately |
| --- | --- | --- |
| Data-at-rest encryption | AES-GCM DEK | Separate purpose/nonce/cryptoperiod and permissions |
| DEK wrapping | KEK/AES-KW or provider scheme | Key-management boundary differs from data |
| Invoice/certificate signing | ECDSA, RSA-PSS, Ed25519 signing key | Signatures carry distinct semantics and trust |
| Webhook authentication | Dedicated HMAC key | Shared secret, not an AEAD tag for data at rest |
| Key agreement | ECDH/X25519 agreement key | Derives shared secret; needs peer authentication/KDF |
| Token encryption | Defined AEAD/hybrid scheme | Distinct token issuer/audience/trust and metadata |
| Password hashing | Argon2id/scrypt/PBKDF2 per policy | Never use raw AES keys or encrypt passwords directly |

### Does the AES-GCM tag allow sharing an HMAC key?

Do not take an **AES encryption key** and use those raw bytes as an HMAC secret. AES-GCM already provides authenticated encryption within its scheme; if the system needs an **independent MAC** for another protocol, generate a separate key or **derive a domain-separated subkey** from an appropriate master via a standard KDF.

### ECDSA/ECDH

Private EC keys may share similar mathematical representations across ECDSA and ECDH, yet **key usage and threat models differ**. In new designs, generate **separate key pairs** for signing and agreement. Do not infer key reuse safety merely from API compatibility.

### KDFs do not turn a weak master into a strong one

If using HKDF to derive `K_encrypt` and `K_mac`, the master must have adequate entropy and `info` must provide unambiguous domain separation. **Compromising the master** can affect all subkeys; never claim those subkeys are information-theoretically independent.

## 18. Designing access control policies in production

### Suggested four principal groups

| Principal | Permitted | Denied / special controls |
| --- | --- | --- |
| **Ingestion writer** | Encrypt new data in scope | Decrypt, Export, ChangePolicy, CreateGrant |
| **Authorized reader** | Decrypt after business authorization | Export raw key, alter IAM, out-of-purpose signing |
| **Key custodian** | Generate/Rotate/Activate per approval | Using DEK to decrypt business data outside duties |
| **Security approver/auditor** | Review, approve, or read logs | Raw keys and any unnecessary cryptographic use |
| **Migration worker** | **Temporary** legacy decrypt and new encrypt | Permanent access to all tenants or admin |
| **Incident responder** | Suspend/revoke within runbook limits | Arbitrarily resuming a compromised key |

### Minimum policy checks

1. **Principal ↔ key ID/version:** do not grant broad wildcard access across keys just for sharing an account.
2. **Operation:** separate Encrypt/Decrypt/Wrap/Unwrap/Sign/Derive by purpose.
3. **Environment and tenant:** production and staging must not share raw secrets against policy.
4. **Data scope:** business APIs must verify end-user permissions, not just KMS principals.
5. **Key state:** pre-activation/suspended/deactivated keys cannot perform new-use against policy.
6. **Rate/quota/time:** curb abuse and protect availability.
7. **Credential issuance:** service identities and grants need TTLs and rotation, never hardcoding.
8. **Indirect privileges:** prevent writers from modifying IAM/trust roles/policies to unlock Decrypt.
9. **Audit and alerts:** log both allow/deny events and policy changes.
10. **Backup/export:** block permissions that allow raw keys to be extracted through secondary paths.

### Pre-deployment negative tests

~~~text
Request:
    principal = ingestion-writer
    key = billing-key-v4
    operation = Encrypt
Expected:
    ALLOW per valid purpose and scope

Request:
    principal = ingestion-writer
    key = billing-key-v4
    operation = Decrypt
Expected:
    DENY

Request:
    principal = ingestion-writer
    key = billing-key-v4
    operation = CreateGrant(Decrypt -> itself)
Expected:
    DENY

Request:
    principal = staging-writer
    key = production-key
    operation = Encrypt
Expected:
    DENY

Request:
    principal = reader
    key = suspended-key
    operation = Decrypt
Expected:
    DENY or handled under approved exception
~~~

**To prove real enforcement**, run integration tests against **KMS/HSM/provider and API gateway**, not merely unit tests of an if-else check.

## 19. Key lifecycle: how does encrypt-only change on rotation?

"Encrypt-only" is not an immutable policy across all phases. When a key expires or is compromised, appropriate states are required for **new use and legacy use**.

| Phase | New Encrypt | Decrypt old data | Controls |
| --- | --- | --- | --- |
| **Pre-activation** | Not yet allowed | Not needed or blocked | Verify key origin, IAM, algorithm, tests |
| **Active** | Per writer policy | Per reader policy | Nonce/AAD/usage limits, audit |
| **Rotation cutover** | New key v2 only | v1/v2 per metadata | Reader-first, writer fencing |
| **Deactivated v1** | **No new encrypt with v1** | Decrypt-only within retention | Narrow scope, no new ciphertexts |
| **Suspended** | Blocked per policy | Possibly fully blocked depending on product | Incident/availability plan |
| **Compromised** | Never use old key for new protection | Legacy only under special incident handling if needed | Replace key, assess exposed data |
| **Destroyed** | No | No | Only after dependency/backup checks |

### Reading data back after rotation

Readers need the **key ID/material version** that encrypted each ciphertext. Do not use a "latest key" alias to blindly attempt decrypting historical data.

### Rewrap vs. re-encrypt

- **KEK rotation / DEK rewrap:** replaces the wrapping key, usually **without changing the DEK or data ciphertext**.
- **DEK rotation / data re-encrypt:** replaces the data-encrypting key, requiring **decrypt–verify then re-encrypt** under a new DEK and new nonce/AAD.

If an **old raw DEK leaked**, merely rewrapping it under a new KEK **does not restore confidentiality**. Evaluate re-encryption and copied data/backups.

### Do not delete old keys too early

Archives and backups may still need key v1. Before destruction, check **wrapped DEKs, ciphertexts, retention, legal holds, and restore drills**. "Writers stopped encrypting with v1" **does not mean** v1 has no remaining dependencies.

## 20. KMS/HSM audits and the raw DEK blind spot

Auditing must prove **who used which key, which operation ran, and the actual outcome**, not just that a "policy allows" it.

### Sample event

~~~yaml
schemaVersion: "1"
eventType: "KEY_USE_DECISION_AND_EXECUTION"
requestId: "req-2030-0642"
principal: "billing-ingestion-prod"
key:
  id: "billing-dek-v7"
  version: "v7"
  purpose: "INVOICE_DATA_ENCRYPTION"
operation: "Encrypt"
environment: "production"
tenantScopeReference: "tenant-ref-7"
authorization:
  decision: "ALLOW"
  policyRevision: "policy-v12"
execution:
  providerResult: "SUCCESS"
  providerEventReference: "kms-provider-request-ref"
observedAtUtc: "2030-06-02T10:00:00Z"
~~~

This is an **academic sample**, not a universal KMS schema. In real providers, an application `Encrypt` event using a DEK may have **no corresponding provider event** if the app holds the raw DEK and executes AES-GCM locally in the JVM.

### Three audit layers to reconcile

1. **Application:** business request, tenant/data scope, key version, decision, and outcome.
2. **IAM/control plane:** policy/key state, grants, approvals, role or alias changes.
3. **KMS/HSM:** cryptographic operation, key reference, principal, and provider result where logging is supported.

### Caching blind spots

A single KMS `Unwrap` can serve **thousands of local Decrypts** if DEKs are cached. Conversely, **zero KMS Decrypt events today does not prove zero data was decrypted**.

Monitor **application and data-access logs** without recording raw keys, plaintext, tokens, HSM PINs, or sensitive payloads.

### Prevent leakage through logs

Never log `SecretKey.getEncoded()`, raw DEK/KEK, plaintext, full HTTP requests containing secrets, crash dumps, or authentication credentials. Log **key ID, key version, principal, purpose, request ID, policy revision, and reason code** with proper retention and access controls.

## 21. Attacks to include in the threat model

### 21.1. Encrypt permission abused to inject forged data

An attacker with writer credentials cannot decrypt, yet can inject **forged payloads**. An AEAD tag indicates the ciphertext was created using the right key; **it does not prove the content was approved by a business owner**.

Countermeasures: **input validation, authentication, authorization, anti-replay, quotas, auditing, and reader-side data validation**.

### 21.2. Decryption oracle via another endpoint

A writer denied KMS `Decrypt` might call an "invoice preview" API lacking tenant checks. That is an **application bypass**, not an AES flaw.

Countermeasures: enforce authorization across every read path; never let decryption endpoints return broad unverified data.

### 21.3. Self-escalation via IAM

A principal lacking `Decrypt` might alter a key policy or create a grant for itself. Countermeasures: **deny/permission boundaries**, role separation, dual control where needed, and permission-change auditing.

### 21.4. Raw key exposure in RAM

When an app holds a raw AES key, an attacker compromising the process can extract the secret. Naming a class `EncryptOnlyKeyManager` creates no boundary against memory extraction.

Countermeasures: **HSM/KMS cryptographic boundaries**, non-exportability where suitable, minimizing plaintext DEKs, process hardening, and cache policies.

### 21.5. Nonce reuse in GCM

An attacker needs no Decrypt permission if encryptions violate nonce uniqueness. Countermeasures: proper nonce allocation, usage limits, and multi-instance/restart/snapshot tests.

### 21.6. Public-key substitution

A sender fetches an attacker-supplied public encryption key and encrypts to the attacker. Countermeasures: **certificate/trust validation**, pinning where appropriate, authenticated discovery, and key versioning.

### 21.7. Private decryption key compromise

A copied recipient private key can compromise historical ciphertexts depending on the scheme. Countermeasures: key protection, rotation, incident response, lifecycle management, and forward-secret protocols where needed.

## 22. Dual control and roles in key use

Not every `Encrypt` call needs two approvers. If a system writes millions of records, requiring two humans to approve every AES-GCM operation is generally **unsuitable**.

Dual control fits better for:

- Creating/activating a **root KEK** or high-risk key material.
- **Changing policies/grants** that allow a writer to Decrypt or Export.
- Exporting/importing sensitive private keys or KEKs.
- Opening an out-of-band **recovery decrypt** path.
- Rotating or destroying wide-impact keys.
- Recovering keys after compromise or performing irreversible data destruction.

### Conceptual RACI sample

| Action | Key owner | Custodian | Security approver | Workload | Auditor |
| --- | --- | --- | --- | --- | --- |
| Select purpose/key type | **A** | C | C | I | I |
| Create key/usage restrictions | A per policy | **R** | C | I | I |
| Encrypt new data | I | I | I | **R** | I |
| Decrypt sensitive data | A per business rule | I | C | **R per authorization** | I |
| Expand Decrypt permissions | **A** | R | **C/Independent approval** | I | I |
| Rotate/destroy key | **A** | **R** | C/Approval | I | I |
| Reconcile logs | I | C | C | I | **R** |

**R/A/C/I indicate responsibility only**, not automated IAM configuration. Control **policy and audit modification rights** so one individual cannot grant themselves access, use a key, and erase evidence.

## 23. Case study: ingestion service forbidden from reading historical invoices

### Context

`billing-ingestion` receives new invoice data. Requirements:

- Encrypt before storage.
- Prevent the ingestion principal from reading back historical invoices.
- `billing-reader` decrypts only invoices belonging to authorized tenants.
- `key-custodian` manages keys without arbitrarily viewing plaintext.
- Post-rotation, old data remains readable.

### Design A — Symmetric key in KMS

1. Provision a key resource for data protection or DEK wrapping, depending on product.
2. Grant the writer **Encrypt-only operation**, blocking `Decrypt` and self-escalation.
3. Grant the reader **Decrypt** in IAM while still verifying **business data access**.
4. Store ciphertext + key ID/version + nonce/AAD/tag per API/scheme.
5. Audit writer `Encrypt`, reader `Decrypt`, policy changes, and key lifecycle.

**Condition:** Do not hand the writer raw DEKs usable for offline decryption if the goal is preventing writer decryption. If the API returns plaintext DEKs to the writer, re-evaluate the threat model or pick a different model.

### Design B — Public-key hybrid

1. The recipient creates an asymmetric encryption key pair inside a protected boundary.
2. The writer receives the recipient's **authenticated public key**.
3. The writer generates a fresh DEK, encrypts the record with AEAD, and **wraps the DEK to the recipient** via a standard hybrid scheme.
4. The recipient holds the private key to unwrap/decapsulate the DEK and decrypt data.
5. Attach recipient metadata, key version, tenant, and AAD; audit at both writer and reader.

**Note:** The writer still sees the plaintext **currently being submitted** and the fresh DEK at creation time, yet lacks the recipient private key to decrypt historical ciphertexts later once secrets are properly disposed of. Do not mistake public-key encryption for sender authorization.

### Comparison

| Criterion | Symmetric KMS Encrypt-only | Public-key hybrid |
| --- | --- | --- |
| Key directly encrypting | KMS secret or DEK by design | Random DEK; public key protects DEK |
| Writer needs private/secret key? | API-dependent; **should not receive raw key for strong write-only** | Only recipient public key (beyond ephemeral DEK) |
| Reader decrypt | KMS/HSM or unwrap DEK per permission | Recipient private key + unwrap DEK |
| Root admin risk | Can alter KMS/IAM | Can expose private key/trust if mismanaged |
| Best fit | Homogeneous workflows inside KMS with enforcement | Sending to independent recipients, write-only clients/endpoints |
| Challenges | API permissions, large payloads, caching/raw DEKs | Public key trust, hybrid packaging, key rotation |

## 24. Case study: writer credential leak and the `GenerateDataKey` bypass

### Scenario

An application is configured as "Encrypt-only" in IAM, yet holds **`GenerateDataKey` returning raw DEKs**. The workload caches one **DEK per tenant** to lower costs. Workload credentials are stolen.

### Analysis

- If the attacker can invoke raw DEKs per tenant or read the cache, they can **decrypt matching ciphertexts** offline via AES-GCM outside KMS.
- A KMS policy denying `Decrypt` on the KEK **does not invalidate** raw DEKs already held by the attacker.
- `DisableKey` in KMS blocks new unwraps, **not DEKs already issued to clients**.
- If raw DEKs were exposed, merely **rewrapping** those same DEKs under another KEK does not restore secrecy.

### Required actions

1. Revoke credentials and audit `GenerateDataKey` permissions, grants, caches, and bypass paths.
2. Inspect KMS/HSM audits, application logs, and data access; **do not assume 0 KMS Decrypts means 0 local Decrypts**.
3. Inventory ciphertexts/records dependent on potentially exposed DEKs.
4. Generate new DEKs from a secure source; evaluate **re-encrypting** data in scope.
5. Determine from root cause whether KEKs or masters also require replacement.
6. Redesign architecture: **per-object DEKs, cache/TTL policies, gateway/HSM boundaries, or public-key hybrid** per threat model.
7. Keep old keys for legacy restore only if policy, retention, and incident response permit.

**Lesson:** Encrypt-only is **the combined set of permissions and key-material boundaries**, not a single IAM label.

## 25. Case study: rotation and data-loss risk under "absolute encrypt-only"

### Context

A team deploys AES key `billing-v1` as an HSM object allowing only `Encrypt` and blocking all `Decrypt`, encrypts production data, and builds no authorized reader/decrypt path.

When archived data must be restored, the team realizes **no authorized subject or key object exists to decrypt**. The HSM enforced policy faithfully, yet **the key management architecture failed to ensure recoverability**.

### What must be designed upfront

- Is plaintext recovery needed later?
- Who is the authorized reader, using which key resource/object and operation?
- Can `Decrypt` be granted to a separate principal without exposing raw keys?
- Is there an approved recovery/backup path if the HSM fails?
- On rotation, do older ciphertexts/backups remain?
- Do retention/legal holds forbid destroying keys?

### When a one-way design is truly right

Some systems aim **never to read data back**, such as collecting hashes or irreversible evidence. In those cases, **encryption where decryption capability exists** may be the wrong primitive; use **cryptographic hashes, password hashing, or secure one-way transformations**, rather than creating an AES key and trying to block all decryption.

**One-way encryption and one-way hash functions are different primitives.** Do not use encryption merely because nobody should read data back if the actual business requirement is **no plaintext recovery function exists**.

## 26. Common mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Thinking an AES key marked `Encrypt-only` cannot decrypt raw bytes | Misunderstands symmetric cryptography | Enforce at KMS/HSM, protect raw material |
| Granting writers `GenerateDataKey` with plaintext while claiming write-only | Raw DEK allows offline decryption | Change boundary/API or shrink cache scope |
| Reusing an AES key for HMAC and wrapping | Mixes purposes, widens blast radius | Separate keys or standard domain-separated KDF |
| Treating an AEAD tag as a digital signature | Does not prove a distinct signer | Dedicated signing key/service if needed |
| Restricting only Java methods | Attacker compromising JVM can read SecretKey | KMS/HSM/OS boundaries and IAM |
| Reusing AES-GCM nonces | Loss of confidentiality/integrity | Nonce uniqueness and usage limits |
| Granting Encrypt role ability to edit IAM | Decrypt permission can be self-granted | Deny self-escalation, SoD |
| Omitting application-level read authorization | Valid KMS Decrypt across wrong tenant | Business authorization + AAD |
| Failing to verify recipient public key | Encrypts data for attacker | PKI/trust/fingerprint |
| Using RSA-OAEP for large files | Violates algorithm bounds | Hybrid AES-GCM + key encapsulation/wrapping |
| Uncontrolled reuse of RSA pair for sign/encrypt | Protocol/key-usage confusion | Separate pairs per purpose |
| Using ECDH without peer authentication | MITM | Standard AKE, peer identity/trust |
| Assuming KMS `ENCRYPT_DECRYPT` means every principal gets Decrypt | Misreads provider model | Operation-level IAM/key policies |
| Ignoring `CKA_EXTRACTABLE` | Keys can leave the HSM | Attributes + provenance + backup audit |
| Disabling Decrypt everywhere and breaking restores | Data loss by design | Approved reader/recovery path |
| New writers keep using key v1 after cutover | Incomplete rotation | Fencing, key version auditing |
| Destroying old key immediately when writer stops Encrypting | Archives/backups unreadable | Dependency/restore checks |
| Rewrapping a leaked DEK and declaring it safe | Raw DEK still decrypts data | Replace DEK, re-encrypt, incident response |
| Disabling KEK while forgetting cached DEKs | Local decryption continues | Cache policy and containment |
| Not logging denials | Misses permission probing/misconfiguration | Provider + app deny auditing |
| Falling back to test keys on KMS errors | Fail-open | HA, error handling, no out-of-policy keys |
| Creating a new alias with unchanged material | No cryptographic rotation occurred | Verify key material version/provenance |
| Leaving purpose and cryptoperiod undefined | Keys used too long or out of function | Inventory, owner, policy, review |

## 27. Production checklist for Encrypt-only key use

1. **Intent:** does "encrypt-only" mean key purpose, principal permission, HSM attribute, or public-key role?
2. **Data requirements:** will data ever require decryption/restoration, by whom, and under what policy?
3. **Algorithm:** use symmetric AEAD or public-key/hybrid matching payload size and trust model?
4. **Key provenance:** are keys generated by CSPRNG/DRBG/KMS/HSM and separated from signing/HMAC/wrapping keys?
5. **Key scope:** do tenant/object/service/environment material and key usage match blast-radius goals?
6. **Writer principal:** allowed only `Encrypt` on exact key/scope; denied `Decrypt`, `Export`, `ChangePolicy`, or self-granting?
7. **Raw material:** does the writer receive or cache plaintext DEKs? If so, does that still satisfy strong write-only requirements?
8. **Reader principal:** allowed `Decrypt` on authorized data only after business authorization and logging?
9. **KMS usage:** is the `ENCRYPT_DECRYPT` key type distinguished from **operation-specific IAM permissions**?
10. **HSM attributes:** are `CKA_ENCRYPT`, `CKA_DECRYPT`, `CKA_EXTRACTABLE`, `CKA_SENSITIVE`, and supported mechanisms verified?
11. **Trust boundary:** is KMS/HSM/non-exportability properly enforced, with process memory, backups, and admin roles reviewed?
12. **Public-key trust:** are recipient public keys/certificates authenticated and updated by key version?
13. **GCM nonce:** is uniqueness under the same key guaranteed across writers, regions, restarts, and DR?
14. **AAD:** are domain, tenant, record ID, and key version canonically bound without leaking sensitive metadata?
15. **Tag verification:** does the reader release plaintext only after GCM authentication tag verification succeeds?
16. **Key separation:** are raw encryption keys kept strictly separate from signing, HMAC, ECDH, or KEK usage?
17. **DEK/KEK:** in envelope encryption, are **DEK Encrypt/Decrypt** and **KEK Wrap/Unwrap** cleanly separated?
18. **Indirect permissions:** can admin, CI/CD, credential managers, policy edits, key exports, or backups bypass Encrypt-only?
19. **Dual control:** do high-risk policy changes, exports, recoveries, or destructions require two approvers where appropriate?
20. **Pre-activation:** are new keys kept out of production until IAM, algorithms, backups, and tests pass?
21. **Rotation:** reader-first, writer uses new key only, legacy decrypts use exact key version without out-of-policy fallbacks?
22. **Key compromise:** are runbooks ready for leaked raw DEKs, KEKs, masters, decryption private keys, or credentials?
23. **Backup/DR:** are historical ciphertext restores tested; are old keys retained while dependencies exist?
24. **Audit:** do app/policy/provider events record actor, operation, key/version, purpose, allow/deny, and result without raw keys?
25. **Negative tests:** are writer Decrypt/Export/CreateGrant blocked; are wrong tenant, suspended keys, and nonce errors caught?
26. **Availability:** are HSM/KMS outages, rate limits, and queues/retries handled without failing open to unapproved keys?
27. **Policy review:** do owner/custodian/security/auditor periodically review grants and out-of-purpose usage?
28. **Final question:** if the writer is compromised, **by what path could an attacker obtain the raw key or call a decryption oracle?** Have all such paths been verified and closed?

## 28. Conclusion

**Encryption key used only to encrypt** is a principle of **restricting key purpose and usage permissions**, not a claim that encryption keys are mathematically incapable of decryption. For **AES**, the same raw secret can both encrypt and decrypt; **KMS/HSM, IAM, non-exportability, key attributes, business authorization, and auditing** are required to separate principal operations. For **public-key encryption**, senders can encrypt with an **authenticated public key**, while the private key stays protected at the recipient for decryption.

Secure designs separate **data-encrypting DEKs** from **DEK-protecting KEKs**, as well as signing, HMAC, and agreement keys. Even when a writer is restricted to Encrypt, the system must still enforce **AES-GCM nonces, AAD, tags, input validation, anti-replay, key versioning, rotation, and historical data handling**. When raw DEKs are handed to an application, KMS Encrypt-only permissions **do not stop offline decryption**. Only by evaluating **true trust boundaries, direct/indirect permissions, caches, backups, IAM, and recovery processes** can an organization assert that a writer truly **lacks unauthorized access to historical plaintext**.
