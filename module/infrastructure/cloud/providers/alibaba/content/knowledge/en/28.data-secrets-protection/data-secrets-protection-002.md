# Envelope Encryption and Customer-Managed Key Selection on Alibaba Cloud

## 1. Lesson Context and Objectives

In the `CLOUD_PROVIDERS_ALIBABA` module, a Java or Spring Boot application may run on ECS, ACK, or serverless; store files in OSS, read/write data to databases in a VPC, and exchange events with other services. HTTPS transport protects data only **in transit**. Once data resides on object storage, disks, snapshots, or backups, the system additionally needs **encryption at rest** alongside an independent key management mechanism.

This lesson belongs to the **Data and Secrets Protection** chapter and focuses on two decisions:

1. **Envelope encryption:** using a Data Encryption Key (DEK) to encrypt content where it is processed, and then using a Key Encryption Key (KEK) in **Alibaba Cloud Key Management Service (KMS)** to encrypt the DEK.
2. **Customer-managed key selection:** when to use a default service key versus when a customer master key (CMK) with a dedicated lifecycle and policy is needed; how to choose key types, permissions, rotation, backup, and manage costs.

After this lesson, learners can trace key flows clearly, integrate KMS into a Java AES-GCM encryption workflow, configure policy-compliant SSE-KMS for OSS, handle metadata and rotation properly, assess risks when keys are disabled or deleted, and verify decryption across failure scenarios.

**Running scenario:** the `document-api` application on ACK receives user documents, stores ciphertext in OSS, and stores metadata in a VPC database. Data must be isolated by tenant, key usage must be auditable, and recovery must work when the application moves across Pods. The examples below assume Java 21 and an authorized KMS instance; key names, regions, permissions, quotas, and prices are illustrative only and must be verified in a real account.

## 2. Understanding the Key Hierarchy: KEK, DEK, and CMK

### 2.1. Why Not Encrypt Every Document Directly with KMS?

Data can be a 100 MB file, a 3 GB video, or millions of small records. Sending entire payloads to KMS `Encrypt`/`Decrypt` APIs increases network latency, costs, and data volume passing through the security service; these APIs also have per-call size limits. **Envelope encryption** sends only a **small DEK** to KMS; data itself is encrypted using a cryptographic library where it is used.

| Concept | Location / Lifecycle | Role |
| --- | --- | --- |
| **Plaintext** | Appears only in components authorized to process data | Unencrypted data |
| **DEK plaintext** | RAM of the encrypting/decrypting process; short-lived | Encrypts content using AES-256-GCM |
| **Encrypted DEK / wrapped DEK** | Stored alongside ciphertext and metadata | Enables recovering the DEK via KMS when authorized |
| **KEK/CMK in KMS** | KMS protects key material; apps reference it by KeyId | Wraps/unwraps DEKs, manages permissions and rotation |
| **Data ciphertext** | OSS, database, backups, or disks | Encrypted content, unreadable without the DEK |
| **Encryption metadata** | Alongside the object or in an integrity-protected metadata table | Identifies KeyId, algorithm, IV/nonce, AAD, version |

In Alibaba Cloud terminology, a **CMK (customer master key)** is a primary key managed in KMS. A CMK may be customer-created/managed or a default key type used by cloud services. Therefore, do not assume every key called "CMK" allows an application to call `GenerateDataKey` directly. Distinguish **key type**, where the key lives, which principals may use it, and which APIs it supports.

### 2.2. Data Flow During Encryption

```mermaid
sequenceDiagram
    autonumber
    participant App as Java Application
    participant KMS as Alibaba Cloud KMS
    participant OSS as OSS/Database
    App->>KMS: GenerateDataKey(KeyId, 32 bytes, optional AAD)
    KMS-->>App: Plaintext DEK + wrapped DEK + metadata
    Note over App: Generate random IV, AES-256-GCM encrypt data locally
    App->>OSS: Store data ciphertext + wrapped DEK + IV + KeyId + metadata
    Note over App: Clear plaintext DEK references/buffers as early as possible
```

**Decryption flow:**

```mermaid
sequenceDiagram
    autonumber
    participant App as Java Application
    participant Store as OSS/Database
    participant KMS as Alibaba Cloud KMS
    App->>Store: Read ciphertext + metadata
    Store-->>App: Data ciphertext, encrypted DEK, KeyId, IV, AAD...
    App->>KMS: Decrypt(encrypted DEK, key/algorithm/IV/AAD)
    KMS-->>App: Plaintext DEK if permissions and key state are valid
    Note over App: AES-256-GCM verify tag then decrypt data
    App-->>App: Return plaintext through authorized path
```

**KMS does not need to read document plaintext.** It participates in protecting the **data key**. This enables encrypting large volumes without sending whole files to KMS. Conversely, the application remains where plaintext appears and must protect RAM, logs, temporary files, object read permissions, and returned responses.

### 2.3. Conceptual Cost and Latency Formula

With **one dedicated DEK per document**:

```text
Encrypt document ≈ 1 GenerateDataKey call + local encryption + store metadata
Decrypt document ≈ 1 Decrypt wrapped DEK call + local decryption

The number of KMS calls does not necessarily scale with MBs of data.
If encrypting 10,000 objects with dedicated DEKs, it may generate about
10,000 DEK generation calls plus unwrap calls when objects are actually read.
```

Narrowly scoped DEK/unwrap caching strategies may be used when throughput requires it, but you must weigh the increased risk surface and TTL policy. **Never share one DEK across all tenants or the entire application lifetime** merely to reduce API call count.

## 3. Choosing Between Default Keys and Customer-Managed Keys

### 3.1. Relevant KMS Options

Under the current KMS model, distinguish:

| Option | Key Management and Scope | Suitable When | Limitations |
| --- | --- | --- | --- |
| **SSE-OSS** | OSS manages the entire encryption/storage key process | Need data-at-rest protection in OSS with minimal key governance requirements | No custom per-application CMK lifecycle |
| **SSE-KMS with default service key** | OSS integrates with KMS and selects a service-managed default key | Want to enable SSE-KMS quickly without creating custom keys | Less control over policies and lifecycle |
| **SSE-KMS with customer-selected CMK** | Customer creates/selects a compatible KMS key; OSS uses it per permissions | Need auditing, separation of duties, revocation, or data-level rotation | Additional permission management, costs, and access loss risk if key is disabled |
| **Application envelope encryption** | App generates DEKs via KMS and encrypts locally; uses software/hardware keys in KMS instance | Want data encrypted **before** writing to OSS/database or per-tenant/object control | Must manage metadata, secure crypto implementation, and decryption lifecycle |
| **Customer-provided key / BYOK** | Customer imports valid key material into KMS | Have key-origin, governance, or compliance requirements | Complexity in key material handling, recovery, and rotation |

**Key point:** a KMS **default service key / default CMK** serves only server-side encryption of corresponding cloud products; **self-managed applications cannot by default use that key type for envelope encryption APIs**. According to KMS envelope encryption documentation, self-managed applications require a **software-protected** or **hardware-protected** key in a KMS instance with a compatible key specification and interface.

### 3.2. When Is a Customer-Controlled CMK Actually Needed?

Choose a customer-managed key when there is a well-defined need, such as:

- Separating keys between **production/staging**, tenants with dedicated requirements, or sensitive data tiers.
- Enabling **separation of duties**: KMS admins, app operators, auditors, and data readers do not share full permissions.
- Needing dedicated policies for **key usage**, disabling, deletion protection, rotation, backup, and auditing.
- Regulatory mandates requiring **hardware-protected keys / HSM**, BYOK, or specific controls.
- Needing ActionTrail evidence of key usage and administrative operations, within the scope of recorded events.

Do not create one CMK **per object**: envelope encryption already solves this with **one DEK per object**. Typically, choose CMKs at the application, environment, data domain, or major tenant level when permission/risk separation is needed. The number of CMKs should reflect governance boundaries, not file counts.

### 3.3. Software-Protected, Hardware-Protected, and Imported Key Material

| Criterion | Software-Protected | Hardware-Protected (HSM) | BYOK / Imported |
| --- | --- | --- | --- |
| Goal | Flexibility and reasonable cost for most applications | Protect key material in HSM for higher compliance requirements | Prove customer-controlled origin of key material |
| Operations | Create/manage KMS instance, access, and lifecycle | Requires KMS hardware instance, quota, and HSM capacity | Requires import, backup, and key material replacement procedures |
| Rotation | May support automatic/manual rotation depending on key type | Depends on instance/key type and support policy | Some import types only support manual operations |
| Cost | Depends on instance, keys, and API usage | Typically requires HSM resources and higher fees | Depends on key/instance type and external operations |
| Risk | Misconfigured permissions or key loss breaks decryption | Additional HSM governance and recovery requirements | Lost key material or faulty import procedure may be unrecoverable |

Do not judge security solely by the "hardware" or "BYOK" label. Real security also depends on identities, permissions, key usage audits, encryption flows, plaintext handling in the application, and recoverability.

## 4. Choosing Server-Side vs. Application-Side Encryption

### 4.1. OSS SSE-KMS: When You Do Not Need to Write Cryptography Yourself

If the goal is solely **protecting data stored in OSS**, server-side encryption with OSS/KMS is usually simpler and less error-prone to integrate:

1. Choose the appropriate bucket and region, and enable default SSE-KMS or set SSE-KMS attributes per object.
2. If using a dedicated key, specify a compatible **CMK ID**; verify IAM/RAM policies and actual OSS/service permissions.
3. OSS receives **plaintext over HTTPS**, then encrypts before persisting; on download, OSS decrypts and returns plaintext to authorized clients.
4. Inspect response/bucket attributes to confirm SSE-KMS was applied; verify CopyObject, multipart upload, and object-creation workflows preserve the right attributes.

**Do not confuse SSE-KMS with end-to-end encryption:** OSS receives plaintext on the server side to encrypt it. If requirements mandate that data leave the application **already in ciphertext** (e.g., ultra-sensitive data or tenant-controlled encryption), you must encrypt client-side before uploading.

Example OSS headers when uploading an object with SSE-KMS:

```http
PUT /reports/2026-11.pdf HTTP/1.1
Host: example-bucket.oss-ap-southeast-1.aliyuncs.com
x-oss-server-side-encryption: KMS
x-oss-server-side-encryption-key-id: <valid-cmk-id>
Authorization: <signed-request>
Content-Type: application/pdf

<binary body>
```

This is an **illustrative header template**; real OSS requests must be properly signed using an official SDK or tool. Do not copy a fake Authorization header and expect it to work. If the bucket has default SSE configured, you do not need to specify the CMK in headers on every upload.

### 4.2. Client-Side Envelope Encryption in the Application

When you need to prevent the storage service from seeing plaintext or enforce per-tenant encryption, the application encrypts locally first:

```text
User -> HTTPS -> Java API -> [AES-GCM plaintext -> ciphertext]
                               |
                            KMS: DEK + wrapped DEK
                               |
                 +-------------+-------------+
                 |                           |
              OSS object                metadata DB
              ciphertext                version, key-id,
                                        wrapped-DEK, IV, AAD
```

You can enable **OSS SSE-KMS as an extra layer** on objects already encrypted client-side; each layer then has its own metadata, permissions, and recovery procedures. Evaluate practical value and cost rather than blindly layering both.

### 4.3. ECS, RDS, and Other Services

ECS disks/snapshots, RDS/PolarDB, and several other services integrate with KMS for encryption at rest. Disk encryption protects data on cloud-managed media, but **does not ensure data is encrypted inside the application before reaching the DB**. A valid query using a DB identity can still read plaintext. Depending on the goal:

- **Disk/database SSE:** protects data while stored in the respective infrastructure; the service processes plaintext as designed.
- **Application-level encryption:** columns/fields/files are encrypted before saving; increases isolation but affects search, indexing, sorting, migrations, and business logic.
- **TLS in transit:** mandatory when data or wrapped DEKs traverse networks; does not replace SSE or client-side encryption.

## 5. Preparing KMS with Proper Boundaries and Identities

### 5.1. Keys and Endpoints

For **self-managed applications on ECS/ACK**, prepare:

1. Choose a **region** hosting a KMS instance close to the application, considering residency requirements, latency, HA/DR, and VPC connectivity.
2. Choose a product-supported **software/hardware key management instance**, then create a **symmetric key** for AES wrapping, specifying the key specification (e.g., `Aliyun_AES_256`).
3. Enable usage policies for only **one application/environment**; restrict `GenerateDataKey` and `Decrypt` permissions to authorized keys rather than granting all keys or deletion permissions.
4. Select an SDK-supported authentication mechanism: **RAM role/STS** via OpenAPI or **Application Access Point (AAP)** in integrations using KMS instance APIs. Documentation versions have different recommendations by API; consult the docs for the specific **gateway, SDK, and authentication** in use rather than mixing arbitrarily.
5. Verify the application has valid networking and TLS to the KMS endpoint; protect certificates/credentials in a secret manager and never log sensitive parameters.

**2026 KMS documentation distinguishes KMS OpenAPI from KMS instance API.** Some sample pages use the KMS instance SDK and AAP; newer integration guidance may prefer Alibaba Cloud SDK + RAM role. When choosing an API/SDK, carefully verify **support for rotation and key versions** in that exact API rather than assuming identical behavior.

### 5.2. Least-Privilege Matrix

| Identity | Typical KMS Permissions | Data Permissions | Permissions to Avoid Granting |
| --- | --- | --- | --- |
| `document-writer` | GenerateDataKey on the CMK used for writing | PutObject to authorized tenant bucket/namespace | DeleteKey, DisableKey, read all objects |
| `document-reader` | Decrypt wrapped DEK for exact key and scope | GetObject for authorized objects | GenerateDataKey on all keys, KMS admin |
| `key-admin` | Manage policy, rotation, and key state per approved changes | No need to read document plaintext | Performing business decrypt requests |
| `auditor` | Read-only metadata, logs, and policies | Usually does not need GetObject/plaintext | Using keys for cryptographic operations |
| `backup-operator` | Approved backup/restore permissions | Encrypted backup data within scope | IAM administration and arbitrary business data reads |

This is a reference design; **key policy, RAM policy, and AAP permission policy** have different scopes of applicability. Key usage permission **does not automatically grant OSS object read permission**; data read permission **does not automatically grant Decrypt** in application-side encryption. Combine both permission layers to prevent crossing tenant boundaries.

### 5.3. Binding Tenant and Object into AAD

AES-GCM supports **Additional Authenticated Data (AAD)**. AAD is unencrypted data authenticated alongside the ciphertext, helping detect attackers swapping metadata or moving ciphertext to another object/tenant. For example:

```text
aad = "v1|tenant:tenant-a|object:invoice-2026-0007"
```

AAD must be **stable**, constructed from trusted sources, and reconstructed **byte-for-byte identically** during decryption. Never generate a new random AAD at read time. Because AAD containing tenant names or business IDs **may appear in metadata**, it should not contain PII or secrets.

**Keep two distinct IVs separate:**

- `wrapIv` from **KMS GenerateDataKey**: used when KMS wraps the DEK with the KEK.
- `dataIv` **generated by the application**: used by AES-GCM to encrypt the data.

The two IVs are not interchangeable. Both may be 12 bytes long in AES-GCM, but they belong to two separate operations.

## 6. Detailed Envelope Encryption Flow

### 6.1. Generating a DEK

In the current KMS **GenerateDataKey** flow, the application sends `KeyId` and `NumberOfBytes=32` to request an AES-256 DEK, optionally sending `Aad` if supported by the API. KMS returns:

- `Plaintext`: unencrypted DEK, residing only in application RAM.
- `CiphertextBlob`: DEK wrapped by KMS using the KEK.
- `KeyId`, `Iv`, `Algorithm`, and `Aad` details needed for decryption, per the API/SDK structure.

Store the **encrypted DEK** and **wrapping parameters**. KMS documentation stresses preserving `CiphertextBlob`, `Iv`, `Algorithm`, and the `Aad` used: missing metadata can make decryption impossible even if the CMK still exists.

In most cases, there is no need to call KMS `Encrypt` for large files; use a DEK and local AES-GCM library. For very short fields, direct KMS encryption may be suitable, but verify data limits, network cost, and throughput.

### 6.2. Local AES-256-GCM

AES-GCM is an **AEAD** (Authenticated Encryption with Associated Data) mode: it provides both confidentiality and integrity verification for plaintext and AAD. Common parameters:

| Component | Example Value | Security Invariant |
| --- | --- | --- |
| Algorithm | `AES/GCM/NoPadding` | Use a standard vetted cryptographic implementation |
| DEK | 32 bytes (256-bit) | Randomly generated; never derived from a simple password |
| `dataIv` | 12 random bytes | **Never reuse a nonce with the same DEK** |
| GCM tag | 128 bits | Do not arbitrarily shorten tag length |
| AAD | UTF-8 bytes with clear schema | Must match identically during decryption |
| Ciphertext | `ciphertext \|\| authentication tag` | Return plaintext only if tag verification succeeds |

A **fresh DEK per object/version** reduces the risk of IV reuse across objects. When encrypting multiple chunks/records under the same DEK, you must have a non-repeating nonce/counter strategy across all chunks, even after retries/crashes; the example in this lesson encrypts each object in a single `doFinal`.

### 6.3. Java 21: AES-GCM Class Connected to KMS via an Adapter

This example **illustrates local cryptographic logic** usable as a business layer. `KmsGateway` is an abstract interface that must be implemented using the **right version of the Alibaba Cloud SDK/API** before running. The goal is separating standard crypto logic from SDK-version details.

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class EnvelopeCrypto {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder B64 = Base64.getEncoder();
    private static final Base64.Decoder B64D = Base64.getDecoder();

    private static final int DATA_KEY_BYTES = 32;
    private static final int DATA_IV_BYTES = 12;
    private static final int GCM_TAG_BITS = 128;

    // Output of KMS GenerateDataKey, typed to bytes according to SDK.
    public record GeneratedKey(
        String keyId,
        byte[] plaintextDek,
        byte[] wrappedDek,
        String wrapAlgorithm,
        byte[] wrapIv,
        byte[] wrapAad
    ) {}

    public interface KmsGateway {
        GeneratedKey generateDataKey(
            String keyId, int numberOfBytes, byte[] wrapAad
        ) throws Exception;

        byte[] decryptWrappedKey(
            String keyId, byte[] wrappedDek, String wrapAlgorithm,
            byte[] wrapIv, byte[] wrapAad
        ) throws Exception;
    }

    // All metadata needed for decryption is stored alongside ciphertext.
    // Sensitive fields such as object/tenant still require access control.
    public record Envelope(
        int schemaVersion,
        String keyId,
        String wrapAlgorithm,
        String wrappedDekB64,
        String wrapIvB64,
        String wrapAadB64,
        String dataIvB64,
        String dataAadB64,
        String ciphertextB64
    ) {}

    public static Envelope encrypt(
        byte[] plaintext,
        String keyId,
        byte[] aad,
        KmsGateway kms
    ) throws Exception {
        // Use the same AAD in wrapping to bind the DEK to the object context.
        GeneratedKey key = kms.generateDataKey(
            keyId, DATA_KEY_BYTES, aad
        );

        byte[] dek = key.plaintextDek();
        byte[] iv = new byte[DATA_IV_BYTES];
        RANDOM.nextBytes(iv);

        try {
            if (dek == null || dek.length != DATA_KEY_BYTES) {
                throw new IllegalStateException("KMS returned invalid DEK");
            }
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(
                Cipher.ENCRYPT_MODE,
                new SecretKeySpec(dek, "AES"),
                new GCMParameterSpec(GCM_TAG_BITS, iv)
            );
            cipher.updateAAD(aad);
            byte[] ciphertext = cipher.doFinal(plaintext);

            return new Envelope(
                1,
                key.keyId(), key.wrapAlgorithm(),
                B64.encodeToString(key.wrappedDek()),
                B64.encodeToString(key.wrapIv()),
                B64.encodeToString(key.wrapAad()),
                B64.encodeToString(iv),
                B64.encodeToString(aad),
                B64.encodeToString(ciphertext)
            );
        } finally {
            // Best effort: Java and JCE may still retain copies on the heap.
            if (dek != null) Arrays.fill(dek, (byte) 0);
        }
    }

    public static byte[] decrypt(
        Envelope stored,
        byte[] expectedAad,
        KmsGateway kms
    ) throws Exception {
        if (stored.schemaVersion() != 1) {
            throw new IllegalArgumentException("Unsupported envelope schema");
        }
        byte[] recordedAad = B64D.decode(stored.dataAadB64());

        // Object/tenant binding determined by the trusted caller.
        if (!java.security.MessageDigest.isEqual(
                recordedAad, expectedAad)) {
            throw new SecurityException("AAD does not match requested object");
        }

        byte[] dek = kms.decryptWrappedKey(
            stored.keyId(),
            B64D.decode(stored.wrappedDekB64()),
            stored.wrapAlgorithm(),
            B64D.decode(stored.wrapIvB64()),
            B64D.decode(stored.wrapAadB64())
        );

        try {
            if (dek == null || dek.length != DATA_KEY_BYTES) {
                throw new SecurityException("Unwrapped DEK has wrong length");
            }
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(
                Cipher.DECRYPT_MODE,
                new SecretKeySpec(dek, "AES"),
                new GCMParameterSpec(
                    GCM_TAG_BITS, B64D.decode(stored.dataIvB64()))
            );
            cipher.updateAAD(expectedAad);

            // Throws AEADBadTagException if ciphertext/AAD/tag was altered.
            return cipher.doFinal(B64D.decode(stored.ciphertextB64()));
        } finally {
            if (dek != null) Arrays.fill(dek, (byte) 0);
        }
    }

    public static byte[] makeAad(String tenantId, String objectId) {
        // Production: normalize/validate IDs first and use an unambiguous
        // encoding (e.g., length prefix or canonical JSON).
        return ("v1|tenant:" + tenantId + "|object:" + objectId)
            .getBytes(StandardCharsets.UTF_8);
    }
}
```

**Requirements for production integration:**

- Implement `KmsGateway` with a supported SDK, mapping `Plaintext`, `CiphertextBlob`, `Iv`, `Algorithm`, and `Aad` accurately; verify bytes/base64 representations in that **exact SDK**.
- Ensure `key.wrapAad` is the exact AAD confirmed by KMS rather than guessing from inputs if SDK behavior varies.
- Do not expose raw `Envelope` objects to unauthorized callers. `wrappedDek` is not plaintext, but it allows decryption when paired with KMS permissions.
- The sample uses `byte[]`, suitable for illustrating small files. For large files, choose officially supported **authenticated streaming encryption/chunking** with an explicit nonce/tag schema; do not load multi-GB files onto the Java heap.
- `MessageDigest.isEqual` compares AAD bytes, but does not replace tenant authorization checks before calling KMS/OSS. Ensure `tenantId/objectId` come from server-side authorization context rather than trusting unverified JSON.
- Even after calling `Arrays.fill`, the Java heap/JCE/provider may still hold DEK copies; this is best-effort lifetime reduction within JVM capabilities, not absolute **zeroization**.

### 6.4. KMS SDK Adapter and Response Lifecycle

The following pseudocode illustrates the mapping; actual SDK syntax differs between **OpenAPI** and **instance API**, and may require AAP/client keys or a RAM role:

```text
generateDataKey(keyId, 32, wrappingAad):
    resp = KMS.GenerateDataKey(
        KeyId=keyId,
        NumberOfBytes=32,
        Aad=wrappingAad
    )
    return (
        resolvedKeyId=resp.KeyId,
        plaintextDek=resp.Plaintext,
        wrappedDek=resp.CiphertextBlob,
        wrapAlgorithm=resp.Algorithm,
        wrapIv=resp.Iv,
        wrapAad=wrappingAad
    )

decryptWrappedKey(stored):
    resp = KMS.Decrypt(
        KeyId=stored.keyId,
        CiphertextBlob=stored.wrappedDek,
        Algorithm=stored.wrapAlgorithm,
        Iv=stored.wrapIv,
        Aad=stored.wrapAad
    )
    return resp.Plaintext
```

KMS OpenAPI may differ from KMS instance API in parameter types, authentication, and version semantics. Never use one client's methods to decrypt ciphertext produced in another format without verifying compatibility documentation.

## 7. Designing Where to Store Ciphertext and Metadata

### 7.1. Minimum Required Stored Fields

An application-encrypted object must carry **sufficient metadata to decrypt independently of any specific Pod**:

```json
{
  "schema_version": 1,
  "object_id": "invoice-2026-0007",
  "tenant_id": "tenant-a",
  "kms_key_id": "key-example-id",
  "wrap_algorithm": "AES_GCM",
  "wrap_iv_base64": "<from-kms-response>",
  "wrap_aad_base64": "<exact-bytes-used-with-kms>",
  "wrapped_dek_base64": "<kms-ciphertext-blob>",
  "data_algorithm": "AES-256-GCM",
  "data_iv_base64": "<fresh-12-byte-iv>",
  "data_aad_base64": "<canonical-object-aad>",
  "ciphertext_location": "oss://private-bucket/encrypted/tenant-a/object-007",
  "ciphertext_checksum_sha256": "<checksum-of-ciphertext>",
  "created_at": "2026-11-29T00:00:00Z"
}
```

This is **illustrative data**, not an official KMS JSON format. Choose whether to store metadata alongside the object in OSS or in a DB based on atomic commit capabilities and rollback mechanisms. If using two systems, prepare to handle upload succeeding while DB commit fails (orphan object), or DB commit occurring before the object exists.

**Losing `wrapped_dek` or `wrapIv` can render the ciphertext undecryptable**, even if the KMS key remains intact. Backups of ciphertext and metadata must preserve their relationship. Beyond a SHA-256 checksum for storage verification, the **GCM authentication tag** is the cryptographic integrity check during decryption; a checksum does not replace authentication.

### 7.2. Preventing Ciphertext Swapping Across Tenants

Even when every object uses its own DEK, an attacker able to alter metadata may try to swap object associations. Defensive design:

1. Authenticated identity must map to the authorized `tenantId`.
2. Object ID/tenant ID metadata from storage must be cross-checked against trusted identity sources.
3. Use AAD containing normalized context; on decryption, recompute `expectedAad` from permissions/server state rather than blindly trusting AAD from the file itself.
4. Verify the GCM tag before returning plaintext to the client.
5. Do not expose raw stack traces/crypto exceptions in HTTP errors, as they can leak internal details.

**Principle:** encryption does not replace access control. An account with broad `kms:Decrypt` and `oss:GetObject` permissions can decrypt documents even when storage encryption is properly implemented.

## 8. Key Rotation, Rewrapping, and Key Deletion

### 8.1. CMK Rotation Differs from DEK Rotation

**CMK rotation** creates a new version of key material in KMS while keeping the same **KeyId**; older versions remain needed to decrypt previously wrapped data. KMS selects the appropriate version during decryption based on metadata/ciphertext and API mechanics.

**DEK rotation** or **re-encryption** replaces the data encryption key of individual objects. It does not happen automatically just because the CMK rotated.

| Operation | What Changes | Must Data Be Re-read/Rewritten? |
| --- | --- | --- |
| **Rotate CMK** | Version of the KEK in KMS | Typically existing ciphertext does not need immediate re-encryption; KMS must retain old versions |
| **Rewrap DEK** | Wrap the same DEK under another KEK/key version | Replaces `wrappedDek` and metadata; body does not necessarily need re-encryption |
| **Re-encrypt object** | New DEK and new data ciphertext | Yes; read plaintext in a trusted zone, then re-encrypt and save |
| **Disable key** | Blocks cryptographic operations via the key | Old data may become undecryptable until re-enabled |
| **Delete key** | Permanently destroys key material after a waiting period | Dependent data may **permanently lose decryptability** |

Do not confuse **rotate** with **delete**. Delete a CMK only after confirming no data, backups, or wrapped DEKs still depend on it; try **disabling first**, monitor impact, and check key associations and application logs.

### 8.2. Notes on SDKs and Key Versions

KMS versions include **OpenAPI `GenerateDataKey` / `Decrypt`** and **KMS instance SDK `AdvanceGenerateDataKey` / `AdvanceDecrypt`**. Documentation on rotation and APIs describes interface/version-dependent behavior: do not assume every `GenerateDataKey` call across every SDK **automatically** uses the new version. Explicitly verify key type, interface, key version, and post-rotation encryption behavior in staging. Especially with BYOK/imported material, automatic rotation support may be restricted.

Testing steps:

1. Encrypt object `A` before rotation and record `KeyId`/metadata.
2. Rotate according to the key's capabilities in staging; do not delete old versions.
3. Encrypt object `B` after rotation, confirming version/behavior per the API docs in use.
4. Decrypt both `A` and `B` using the same application and current permissions.
5. To retire an old key, plan **rewrap/re-encrypt** in small batches with checkpoints and rollback; never delete the key mid-way.

### 8.3. Backups, DR, and Cross-Account / Cross-Region Sharing

Schedule backups according to the KMS instance/key type capabilities and test restores. Software and hardware KMS instances have **different backup scopes**; hardware key material may fall under separate HSM backup procedures. Do not assume database or OSS backups **already** contain KMS key material.

For cross-region DR or cross-account setups, verify:

- Which account/region holds keys, key policies/RAM/AAP, and valid access permissions?
- Can the key be restored/replicated through supported mechanisms? Do not assume an identical KeyId name across regions means identical key material.
- Must DEKs be rewrapped under a destination key before moving data?
- Do application RTO/RPO targets account for KMS recovery time, quotas, and API availability?
- If the KEK is lost with no valid backup, ciphertext backups **are insufficient** to recover plaintext.

## 9. Common Envelope Encryption Integration Errors

| Symptom | Possible Cause | How to Isolate |
| --- | --- | --- |
| `AccessDenied` on `GenerateDataKey` | RAM/key policy/AAP lacks permission or wrong KeyId | Inspect current identity, resource scope, policies, and region |
| `Decrypt` fails even though key exists | Wrong `CiphertextBlob`/`Iv`/`Algorithm`/`Aad` | Compare original metadata and the API that created the ciphertext |
| `AEADBadTagException` in Java | Ciphertext, data IV, or AAD altered; wrong DEK | Flag integrity failure, do not return plaintext, check object version |
| Cross-tenant file swap detected | Server used AAD from untrusted input | Derive tenant from identity, compute expected AAD independently |
| Fails to decrypt after rotation | API/SDK/version mismatch or key disabled | Check key state, SDK, version, and test old/new objects |
| Fails to decrypt after key deletion | Key material permanently destroyed | Recovery is possible only if a valid key backup and supported restore exist |
| `KMS unavailable / throttling` | Network, DNS, IAM, quota, service incident | Bounded retries with jitter, timeouts, circuit breaker, and observability |
| App heap spikes during encryption | Reading entire file into `byte[]` | Streaming/chunked AEAD; backpressure and file size limits |
| File leaked in logs | Logging plaintext, DEK, tokens, or full requests | Purge dangerous logs, run incident response, fix logging policy |
| High KMS costs | Generating/unwrapping keys too often or lacking sensible batching | Measure calls/object, latency, cache policy, and billing |
| OSS SSE-KMS fails with key error | Region/key ID/authorization mismatch | Check bucket region, CMK, headers, and IAM/OSS permissions |
| Cannot query data after app-level encryption | DB/OSS stores only ciphertext | Design separate search/index fields; avoid decrypting full datasets |

### 9.1. Retries Must Not Compromise Integrity

On a `GenerateDataKey` timeout, the application **must not proceed with encryption without a valid DEK**. Retrying may return a new DEK; each object version needs its corresponding metadata. On `Decrypt`, retry only classified transient errors (network/5xx/throttling) within a deadline; do not retry indefinitely on `InvalidCiphertext`, `AccessDenied`, or bad authentication tags.

If the application uploads ciphertext successfully but DB metadata fails, use an **idempotency key/object version** and safe cleanup. Do not overwrite a file before its corresponding decryption metadata is persisted.

## 10. Optimizing Performance, Cost, and Observability

### 10.1. Sizing and Throughput

KMS calls typically exchange only small DEKs, whereas local AES-GCM has CPU/I/O cost proportional to file size. Measure separately:

- `GenerateDataKey` and `Decrypt` p50/p95/p99 latency.
- KMS 4xx/5xx error rate, throttling, timeouts, and retry counts.
- Encryption/decryption throughput in MB/s, CPU usage, and peak memory.
- DEKs/object, KMS calls, cache hits (if any), and cost per 1,000 objects.
- Stored data volume, metadata overhead, and OSS/DB fees.
- Count of undecryptable objects, integrity failures, and key policy denial rate.

Reducing KMS calls via **caching** can improve latency, but introduces risks: plaintext DEKs live longer, can be read from memory dumps, or reused out of scope. Never share DEKs across tenants or store plaintext DEKs in Redis/disk. If caching is unavoidable, use short TTLs bound by identity/tenant, cap entry counts, obtain security team sign-off, and never skip authorization checks.

### 10.2. Logging and Auditing

| Should Log | Should Not Log |
| --- | --- |
| Request ID/correlation ID, allowed key **ID**, region, operation, outcome | Document plaintext |
| KMS API latency, normalized error code, provider request ID | Plaintext DEK |
| Pseudonymized object ID, categorized tenant ID, schema version | API AccessKey, client key, AAP secret, credential headers |
| Rotation events, key status changes, access denials, counts | Full ciphertext/wrapped DEKs in open logs |
| ActionTrail/RAM audit per policy | Raw request bodies, PII, and sensitive stack traces |

A Key ID is **not** a secret equivalent to key material, yet it remains sensitive infrastructure metadata; expose it only where needed. Monitor using CloudMonitor/SLS/ActionTrail based on feature and region availability; verify which KMS events are audited before relying on them as compliance evidence.

### 10.3. Cost Estimation

Do not assume a single flat rate for every KMS instance. Cost depends on **software/hardware instance type, key/version quotas, request volume, HSM, backup, and networking**, in addition to OSS/database costs.

Purely illustrative calculation: each day a system encrypts 100,000 new objects and decrypts each object twice on average:

```text
GenerateDataKey ≈ 100,000 calls/day
Decrypt         ≈ 200,000 calls/day
Total           ≈ 300,000 KMS operations/day
30 days         ≈ 9,000,000 operations/month
```

This figure excludes retries, rotation/rewrapping, caching effects, or integrated service operations. Gather actual API call counts and the KMS pricing table for the target region/edition to budget; include app-side encryption CPU costs and ciphertext/metadata storage.

## 11. Secure Deployment Workflow on Alibaba Cloud

### 11.1. Proposed Architecture for `document-api`

```mermaid
flowchart TD
    C["Authenticated HTTPS Client"] --> G["Gateway / API auth"]
    G --> A["document-api on ACK: authorization & AES-GCM"]
    A <-->|"GenerateDataKey / Decrypt, TLS"| K["KMS instance + CMK"]
    A -->|"ciphertext + object version"| O["Private OSS bucket"]
    A -->|"metadata + wrapped DEK"| D["RDS in VPC"]
    A --> M["SLS/CloudMonitor: metrics & audit, no plaintext"]
    K --> T["ActionTrail/KMS audit"]
    O --> B["Backup/replication policy"]
    D --> B
```

**Write path:**

1. Authenticate user/tenant and verify object creation permission.
2. Derive canonical context and enforce file size/type limits.
3. Generate DEK via KMS with an approved CMK; capture complete response metadata.
4. Encrypt locally using AES-GCM, protecting plaintext and DEK buffers.
5. Upload ciphertext to the private bucket; persist metadata with object version and wrapped DEK transactionally/idempotently.
6. Confirm upload success only once metadata and ciphertext are synchronized; track orphan cleanup.
7. Emit metrics/traces without secret data.

**Read path:**

1. Authenticate identity and authorize tenant/object access.
2. Read validated metadata and retrieve ciphertext for the exact object version.
3. Have KMS unwrap the DEK with exact parameters.
4. Recompute expected AAD from server-side context, verify AES-GCM tag, and decrypt.
5. Return data over TLS; do not cache plaintext openly; clear sensitive buffers where possible.

### 11.2. Pre-Production Checklist

- [ ] CMK is the right **software/hardware type in a KMS instance** if using self-managed envelope encryption; do not mistakenly use a default service key.
- [ ] Key owner, storage region, RAM/AAP permission policies, alias/versioning, rotation schedule, and deletion protection are defined.
- [ ] Each object/version has a proper DEK and data IV, AES-GCM tag/AAD verified, and complete metadata.
- [ ] Backend enforces tenant and object authorization before decryption; credentials are provisioned securely.
- [ ] OSS bucket is private with TLS and minimal data permissions; RDS/database metadata has backups and transactional logic.
- [ ] KMS unavailability/throttling/timeouts have bounded retries, alerts, and safe error responses.
- [ ] Disable/enable, rotation, and restore/DR have been tested in staging; never test key deletion on production.
- [ ] No DEK/plaintext logging; retention/auditing and credential-leak response plans are in place.
- [ ] KMS call volume, CPU, memory, p95, and costs are measured with headroom for ECS/ACK scale-out.

## 12. Hands-on Exercises and Acceptance Criteria

### Exercise A — Explain the Key Hierarchy

Draw a KEK/DEK diagram with 3 objects, each having a 256-bit DEK; one shared CMK protects the 3 DEKs. Label clearly what stays in KMS, what stays in application RAM, and what is stored in OSS/DB. Explain why sharing one CMK does not mean sharing the same DEK across documents.

### Exercise B — Java AES-GCM and Metadata

1. Using the `KmsGateway` interface from the example, build a **test-only fake gateway** with a test wrapping key; never copy test keys into production.
2. Encrypt a long UTF-8 string containing Vietnamese and Unicode characters; decryption must match byte-for-byte.
3. Modify 1 byte of `ciphertext`, 1 byte of `dataIv`, and change `expectedAad`: all must fail safely.
4. Ensure JSON metadata serialization/deserialization does not alter IV/AAD/wrapped key bytes; test across process restarts.
5. If an appropriate KMS account is available, implement a real adapter using OpenAPI/SDK and a test key in a KMS instance; confirm provider RequestId/latency and verify DEKs are not logged.

### Exercise C — OSS SSE-KMS

1. Create a private test bucket and enable SSE-KMS with a default key or approved CMK.
2. Upload a small object and inspect SSE attributes from the console/response.
3. Attempt access using a principal without GetObject permission; distinguish object read denial from KMS Decrypt denial.
4. Compare SSE-KMS with application-side encryption before upload: does OSS see plaintext on the ingest path, and who manages metadata?

### Exercise D — Rotation and Operations

1. Create object `A` before rotation in staging.
2. If supported by the key, perform a valid rotation; create object `B` and decrypt both.
3. In a test environment, try **disabling then enabling the key** to verify the impact on Decrypt calls; **never delete keys protecting real data**.
4. Measure p95 KMS latency, total operations, and error counts; estimate monthly API volume from expected load.
5. Write runbooks for `AccessDenied`, mismatched AAD, lost metadata, API 5xx, disabled key, and cross-region DR.

**Passing criteria:** learners demonstrate that ciphertext + wrapped DEK + IV/AAD/KeyId can decrypt after restarts and after supported rotation; altered AAD/ciphertext is rejected; appropriate CMK selection for applications versus default SSE keys; and a complete plan for permissions, backups, retention, recovery, and cost control.

## 13. Review Questions

1. What are the differences among **DEK**, **KEK/CMK**, **wrapped DEK**, and **data ciphertext**?
2. Why use envelope encryption instead of sending a 1 GB file to `KMS.Encrypt`?
3. At which step does OSS SSE-KMS protect data? Does it replace client-side encryption?
4. Can a default service key be used by self-managed Java applications for all envelope encryption APIs?
5. What happens if `dataIv` or `Aad` is altered during GCM decryption?
6. Why must `CiphertextBlob`, `Iv`, `Algorithm`, and `Aad` from KMS all be stored?
7. When a CMK rotates, is old ciphertext automatically re-encrypted with a new DEK?
8. Why is **deleting a CMK** more dangerous than rotating it, and why are ciphertext backups alone insufficient?
9. How do two separate roles for `oss:GetObject` and `kms:Decrypt` reduce risk?
10. When traffic increases 10x on ACK, how do KMS API calls, CPU, and costs change?

## Official References

- [Alibaba Cloud KMS — Use envelope encryption](https://www.alibabacloud.com/help/en/kms/key-management-service/use-cases/use-envelope-encryption): KEK/DEK and application integration guidance.
- [KMS — GenerateDataKey](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/generatedatakey-2): `Plaintext`, `CiphertextBlob`, `Iv`, `Algorithm`, and `Aad`.
- [KMS — Decrypt](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/decrypt-2): DEK unwrapping operation and matching parameter requirements.
- [KMS — Key management types](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/overview-of-key-management): default/service keys, software/hardware CMKs, and API integration.
- [KMS — Key rotation](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/configure-key-rotation): rotation policy, key versions, and support scope.
- [KMS — Manage keys](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-keys-2): key state, deletion protection, and scheduled deletion.
- [KMS — How KMS works with RAM](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/how-kms-works-with-ram): API/resource access control.
- [KMS — Manage AAPs](https://www.alibabacloud.com/help/en/kms/key-management-service/manage-aaps-1): identity, resource scope, and network rules per SDK.
- [KMS — Backup management](https://www.alibabacloud.com/help/en/kms/key-management-service/backups): backup capabilities of KMS software/hardware instances.
- [OSS — Data encryption](https://www.alibabacloud.com/help/en/oss/user-guide/data-encryption/): SSE-OSS, SSE-KMS, and client-side encryption.
- [OSS — Server-side encryption](https://www.alibabacloud.com/help/en/oss/user-guide/server-side-encryption-8): how OSS integrates with CMKs.
- [NIST SP 800-38D — Galois/Counter Mode (GCM)](https://csrc.nist.gov/pubs/sp/800/38/d/final): AEAD, nonce, and authentication tag principles.

*This lesson was compiled based on reference documentation up to **29/11/2026**. Before production deployment, verify regions, key/instance types, OpenAPI vs. instance API, rotation policies, RAM/AAP permissions, quotas, and current pricing. Academic content will undergo further review in the Content QA stage of the workflow.*
