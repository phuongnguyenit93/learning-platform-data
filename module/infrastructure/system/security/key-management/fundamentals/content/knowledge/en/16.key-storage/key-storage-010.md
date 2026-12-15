# Separating Keys from Ciphertext (Separating Cryptographic Keys from Encrypted Data)

## 1. Why Must Keys Be Separated from Ciphertext?

**Ciphertext** is data transformed by an encryption algorithm. A **cryptographic key** is the secret factor determining who can decrypt or execute corresponding cryptographic operations. If an application stores a **plaintext encryption key** right alongside ciphertext, under the same read permissions and inside the same backups, a single data breach exposes **both the ciphertext and the ability to decrypt it**.

Flawed design example:

~~~json
{
  "documentId": "invoice-901",
  "ciphertext": "BASE64_CIPHERTEXT",
  "aesKeyPlaintextBase64": "BASE64_SECRET_KEY",
  "nonce": "BASE64_NONCE"
}
~~~

**Base64 is encoding, not confidentiality protection.** Anyone reading that record can decode the raw key and decrypt the data.

A sound design establishes an **independent security boundary**: permission to read ciphertext **does not automatically allow reading plaintext keys or invoking decryption services**. Typically, ciphertexts live in databases or object storage, while critical key material stays protected in a **KMS/HSM** or a secret-storage boundary with separate IAM, auditing, rotation, and recovery.

Within the **Key storage** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this principle connects across the full lifecycle—**generation, provisioning, storage, usage, rotation, revocation, and destruction**—spanning symmetric/asymmetric cryptography, digital signatures, DEKs/KEKs, envelope encryption, access control, and auditing.

**Core idea:** "Separating keys from ciphertext" refers to **separating secrets and key-usage authority**, not necessarily forcing every key-related byte onto a separate physical machine.

## 2. Distinguishing Plaintext Keys, Wrapped Keys, and Metadata

| Component | Meaning | Can It Sit Next to Ciphertext? |
|---|---|---|
| **Plaintext DEK** | Key directly encrypting/decrypting data | **Should not be persisted** alongside ciphertext under the same read privileges |
| **Plaintext KEK** | Key protecting/wrapping DEKs | **No**; protect separately in KMS/HSM or equivalent boundary |
| **Encrypted/wrapped DEK** | DEK wrapped under a KEK | **Yes**, provided wrapping and key policies are sound |
| **Ciphertext** | Encrypted data | Yes; primary storage payload |
| **Nonce/IV** | Algorithm parameter; for AES-GCM must be unique per key | Typically yes; not secret by default |
| **Authentication tag** | AEAD integrity/authenticity value | Yes; mandatory to verify on Decrypt |
| **AAD** | Data authenticated without encryption | Yes, if non-secret and stably encoded |
| **Key ID/material version** | Reference identifying which key to use | Yes; neither a secret nor proof of authorization |
| **Algorithm/format version** | Tells readers the format | Yes, permitting only allowlisted algorithms |
| **Public verification key/certificate** | Public under trust policy for `Verify` | Yes; **private signing keys** must still be protected separately |

> **Important exception not to misunderstand:** In **envelope encryption**, placing an **encrypted DEK** alongside ciphertext is standard and valid. The secrets needing separate protection are **plaintext DEKs and the KEK/unwrap capability**.

A storage record may look like:

~~~text
DATA STORE
+-------------------------------------------------+
| tenant / document ID                            |
| ciphertext + GCM tag                            |
| nonce + AAD schema version                      |
| encryptedDEK + KEK keyRef / material version    |
+-------------------------------------------------+

KMS/HSM / SEPARATE KEY TRUST BOUNDARY
+-------------------------------------------------+
| KEK / protected key material                    |
| IAM, key policy, grants, approved operations    |
| key lifecycle, audit, recovery                  |
+-------------------------------------------------+
~~~

Authorized applications may process plaintext DEKs **briefly in RAM** when required by algorithms; that never justifies logging DEKs or persisting them in plaintext beside ciphertexts.

## 3. Threat Model: What Incidents Does Key Separation Protect Against?

| Scenario | If Ciphertext & Plaintext Key Share Permissions | If Encrypted DEK + KMS/KEK Are Separated |
|---|---|---|
| Database dump leaked | Attacker can decrypt directly | Dump holder lacks automatic DEK unwrap rights |
| Storage backup stolen | Backup may hold both key and data | Backup holds ciphertext/wrapped DEKs; still needs KEK |
| SQL read-only credential leaked | `SELECT` effectively grants decryption | DB read access does not confer KMS permissions |
| App credential with KMS `Decrypt` stolen | Can decrypt | **Still dangerous**: KMS can become a decryption oracle |
| Process memory/heap dump leaked | Exposes raw secrets | Short-lived DEKs in RAM remain at risk; minimize lifetime |
| Key policy/grant modified without authorization | No independent safeguard | KMS boundary can be breached by IAM/policy misuse |
| Backup recovery key leaked | Broadly unlocks data | Recovery keys and copies require separate governance |

### 3.1. Key Separation Is Not an Absolute Defense

If an attacker compromises an **application process** that can both read ciphertext and call KMS `Unwrap`, the attacker retrieves plaintext via the API **without ever exporting the KEK**. Therefore, combine:

- Business authorization by user, tenant, and object prior to decryption.
- KMS IAM/key policies scoped by workload, key, region, and purpose.
- Separation between KMS key administration and data-plane `Decrypt`/`Unwrap`.
- Auditing of both KMS operations and data access, with anomaly detection.
- Narrowing how much data any single service can decrypt to curb blast radius.
- Protecting workload identities, tokens, logs, snapshots, and endpoints.

**Keeping keys in KMS eliminates certain raw-material leak paths; it does not strip power from principals authorized to invoke cryptographic operations.**

### 3.2. Three Goals to Verify

- **Confidentiality:** are ciphertext and metadata alone insufficient to recover plaintext?
- **Integrity:** can an attacker swap encrypted DEKs, `keyRef`, nonces, AAD, or ciphertexts undetected?
- **Availability:** if a KEK becomes temporarily unavailable or is destroyed, can legitimate data still recover per policy?

A design focused solely on secrecy that destroys a KEK while encrypted DEKs/backups depend on it causes **unrecoverable data loss**.

## 4. Common Storage Anti-Patterns

### 4.1. Storing Plaintext AES Keys in the Data Table

~~~sql
-- ANTI-PATTERN: Never use in production systems.
CREATE TABLE encrypted_documents_bad (
    document_id VARCHAR(120) PRIMARY KEY,
    ciphertext BYTEA NOT NULL,
    nonce BYTEA NOT NULL,
    plaintext_aes_key BYTEA NOT NULL
);
~~~

If any table-reading account leaks, the attacker obtains both the plaintext key and the encrypted data.

### 4.2. Two Files Side by Side, Sharing Permissions and Backups

~~~text
/exports/q4/
  report.enc
  report.key
~~~

**Two filenames do not create two security boundaries** if both are read or backed up by the same identity.

### 4.3. Hardcoding Keys in Source or Container Images

~~~java
// ANTI-PATTERN: illustrative mistake only; never use in production.
final byte[] key = new byte[32]; // If fixed as a secret in source code.
~~~

Source, images, CI artifacts, release bundles, and heap dumps scatter uncontrolled copies. Moving hardcoded secrets to environment variables improves deployment hygiene yet leaves process reads, runtime injection, logging, and backups unresolved.

### 4.4. Master Password Beside Ciphertext

~~~text
encryptedDEK = Encrypt(DEK, localMasterSecret)
localMasterSecret = string placed in same config/storage backup
~~~

Even though the DEK looks wrapped on paper, placing the unwrapping secret in the same permission domain leaves separation weak.

### 4.5. Deriving DEKs from Tenant IDs or Static Strings

**`SHA-256(tenantId)`**, hostnames, timestamps, common passwords, or app names do not yield high-entropy DEKs. Even without storing keys beside ciphertext, adversaries can **recompute keys** once they know the formula. **Secure key storage cannot compensate for weak key generation.**

## 5. Architectural Boundaries: Data Plane, Key Plane, and Business Authorization

A KMS-backed architecture separates:

- **Data plane:** applications and databases/object stores handling ciphertexts, metadata, encrypted DEKs, and data access rights.
- **Key control plane:** KMS/HSM, key policies, grants, key states, rotation, revocation, and backups.
- **Business authorization plane:** application checking whether the user/tenant may access that specific object.
- **Audit plane:** protected logging systems, ideally administered independently.

~~~mermaid
flowchart LR
    U["User / workload"] --> A["Application: authn + tenant authz"]
    A --> D["Storage: ciphertext + wrapped DEK"]
    A --> K["KMS/HSM: KEK + IAM"]
    K --> A
    O["Data/key owners"] --> P["Policy + approval"]
    P --> K
    L["Independent audit"] --> E["KMS and app events"]
    K --> E
    A --> E
~~~

### 5.1. Privilege Separation Matters More Than Separate Machines

If a storage admin also holds **`ChangeKeyPolicy`/`GrantDecrypt`** and reads ciphertexts, one account can defeat both layers. Inspect **effective IAM permissions**, group memberships, role assumptions, cross-account grants, policy-edit rights, and audit sinks.

Separating cloud accounts/projects, operators, roles, and backup policies reduces risk, yet **a super-admin spanning both accounts** still requires compensating controls.

## 6. Envelope Encryption: Principles and Write Flow

Envelope encryption combines:

- **DEK (Data Encryption Key)** to encrypt data using AEAD, e.g., AES-GCM.
- **KEK (Key Encryption Key)** to protect the DEK via appropriate key wrapping/encryption.
- **Encrypted DEK**, which may sit alongside ciphertext.
- **Key reference/material version** pointing to the exact KEK for recovery.

Conceptual equations:

\[
(C,T) = \mathrm{AEAD\_Encrypt}(DEK,N,P,A)
\]

\[
E_{DEK} = \mathrm{Wrap}_{KEK}(DEK,\mathrm{context})
\]

where \(P\) is plaintext, \(N\) is nonce, \(C\) is ciphertext, \(T\) is tag, and \(A\) is AAD. Notation `Wrap` does not imply every KMS shares identical algorithms or APIs.

### 6.1. Encryption Flow

~~~mermaid
sequenceDiagram
    participant A as Authorized app
    participant K as KMS/HSM
    participant S as Data storage
    A->>A: Authn + business authorization
    A->>K: GenerateDataKey or equivalent mechanism
    K-->>A: Temporary plaintext DEK + encrypted DEK if API supports
    A->>A: AES-GCM encrypt, nonce/AAD per policy
    A->>S: Ciphertext + tag + nonce + encrypted DEK + keyRef
    A->>A: Minimize plaintext DEK retention
~~~

When KMS **returns a plaintext DEK**, it lives briefly inside the process and must be shielded from logs, memory dumps, swap, crash reports, and cleanup bugs. Some providers/designs support **in-HSM operations or client key handles without exporting plaintext keys**.

### 6.2. Decryption Flow

~~~mermaid
sequenceDiagram
    participant A as Authorized reader
    participant S as Data storage
    participant K as KMS/HSM
    A->>A: Check user/tenant/object permissions
    A->>S: Read encrypted record
    S-->>A: Ciphertext, tag, nonce, encrypted DEK, keyRef
    A->>A: Validate format, keyRef, and bindings
    A->>K: Unwrap encrypted DEK with approved context
    K-->>A: Temporary plaintext DEK if API allows
    A->>A: AES-GCM Decrypt + verify tag/AAD
    A-->>A: Expose plaintext only after verification succeeds
~~~

**Never release plaintext before the AEAD tag verifies.** For streaming decryption, consume data only after authentication completes per protocol/library rules.

### 6.3. KMS APIs Differ

Method names like **`GenerateDataKey`** exist only on providers supporting them. Other KMSs/HSMs offer `Generate`, `Encrypt`/`Decrypt`, `Wrap`/`Unwrap`, or hardware-contained key processing. Base your design on **actual provider capabilities**, never assuming every KEK is exportable or every system lets plaintext DEKs leave the provider.

## 7. Secure Ciphertext Record Formats

Data records require sufficient metadata for long-term decryption **without holding plaintext DEKs or KEKs**:

~~~json
{
  "formatVersion": 2,
  "algorithm": "AES-256-GCM",
  "keyRef": "kms/prod/orders-kek",
  "materialVersion": "v7",
  "encryptedDek": "BASE64_WRAPPED_DEK",
  "nonce": "BASE64_96_BIT_NONCE",
  "ciphertextAndTag": "BASE64_CIPHERTEXT_TAG",
  "tenantId": "tenant-42",
  "objectId": "invoice-901",
  "aadVersion": 2
}
~~~

This is an **illustrative schema**, not a standard API across providers.

| Field | Why Needed | Control |
|---|---|---|
| `formatVersion` | Supports schema/key rotation | Reject algorithm downgrades |
| `algorithm` | Selects proper AEAD | Only from approved allowlist |
| `keyRef`/`materialVersion` | Locates right KEK | Enforce scope; never let callers choose arbitrary keys |
| `encryptedDek` | Holds wrapped DEK | Verify integrity/context per wrapping scheme |
| `nonce`/`IV` | AEAD decryption | GCM must never repeat per DEK |
| `ciphertext`/`tag` | Data and authenticity proof | Tag verification mandatory |
| `tenant`/`object` | Business binding | Validate against trusted sources; bind in AAD |
| `aadVersion` | Ensures consistent AAD reconstruction | Deterministic canonical encoding |

**Nonces and tags are not plaintext keys.** In AES-GCM, they commonly sit next to ciphertexts. Nonces need not be secret, yet per-key uniqueness is mandatory and tags must never be skipped.

### 7.1. Metadata Must Not Self-Authorize

Attackers may alter `keyRef`, `tenantId`, or `algorithm` in stored records. The system must:

1. Cross-check `keyRef`/tenant against **verified identity and object ownership**.
2. Use AAD to authenticate relevant schema fields.
3. Bind encrypted DEKs with **KMS encryption context** where supported.
4. Enforce **`algorithm`/`formatVersion` allowlists**, rejecting downgrades.
5. Reject records with invalid tags; never fall back to weak modes.

**AAD is authenticated but unencrypted.** AAD does not replace business authorization and does not hide public values as secrets.

## 8. Key References, Aliases, and Decrypt Permissions

A key ID like:

~~~text
kms/prod/region-x/orders-kek
~~~

is a **reference**, not a plaintext key or a decryption license. Callers still need KMS permissions, and applications must still authorize access to business data.

### 8.1. Aliases Do Not Always Identify One Immutable Material

An alias can point to a new KEK after rotation. Historical ciphertext records must retain **metadata sufficient to decrypt with the exact key/version** matching the provider's versioning model. Never assume `"latest"` works for all old encrypted DEKs.

### 8.2. Key IDs Are Not Secrets, Yet Remain Sensitive Metadata

Key references can expose account/tenant/architecture details; restrict log/dashboard visibility per policy, yet **hiding key IDs never substitutes for protecting key material or IAM**.

## 9. Physical Separation vs. Cryptographic Separation

| Approach | Benefit | Limitation |
|---|---|---|
| Plaintext key and ciphertext in same DB/file | Easy to write demos | Single storage breach compromises decryption |
| Plaintext key in separate secret store sharing admin/backups | Adds separate ACLs | Single identity may still access both key and data |
| Encrypted DEK next to ciphertext, KEK in KMS/HSM | Separate key boundary, IAM/auditing, rotation | Services with `Unwrap` rights must still be protected |
| Crypto operations in HSM, non-exportable keys | Narrows raw key-byte leakage | Does not prevent `Sign`/`Decrypt` API abuse |
| Client-side keys absent from servers | Server compromise does not yield keys | Recovery, endpoint compromise, key distribution are harder |

**Physical separation works only when permissions and trust domains also differ.**

### 9.1. Client-Side Encryption

In true E2EE architectures, servers hold only ciphertext while keys live on clients. However, client endpoints can still be compromised, key recovery and sharing require secure protocols, and servers cannot process plaintext directly. **Never call a system "zero-knowledge" if servers can still retrieve plaintext DEKs via APIs or secret stores.**

## 10. IAM and Separation of Duties

| Role | Appropriate Permissions | Should Not Have by Default |
|---|---|---|
| Storage reader | Read ciphertexts and encrypted DEKs per dataset | Broad KMS `Decrypt`/`Unwrap` |
| Encrypt workload | `GenerateDataKey`/`Wrap`/`Encrypt` within key scope | `DeleteKey`/`ChangeKeyPolicy` |
| Decrypt workload | `Decrypt`/`Unwrap` scoped to tenant and object policies | Self-granting or editing key policies |
| KMS operator | Rotation, state management per approval | Read plaintext business data |
| IAM admin | Controlled identity/role administration | Arbitrarily invoke KMS decryption |
| Data/key owner | Purpose, retention, lifecycle decisions | Direct access to all private keys |
| Auditor | View usage/changes and evidence | `Decrypt`/`Sign` or modify logs |

**Effective permissions** matter more than role names. A user lacking direct `Decrypt` who can **edit IAM/key policies or `AssumeRole`** to acquire `Decrypt` still bypasses SoD.

### 10.1. Workload Privileges Differ from End-User Privileges

A service holding KMS `Decrypt` **does not prove** an end user may view a specific record. Proper order: authenticate user → check tenant/object/business policy → read encrypted record → KMS unwrap under workload IAM → AEAD verify → return plaintext only if valid → audit.

Never turn a service into a **decryption oracle** via APIs accepting arbitrary `encryptedDek`/`keyRef` and calling KMS without data authorization.

## 11. Multi-Tenancy: AAD, Encryption Context, and Confused Deputy

Multi-tenant apps can assign dedicated KEKs per tenant/domain to shrink blast radius, or share a KEK under strict context/IAM controls when design permits.

Risk example: a tenant A user submits tenant B's ciphertext/`encryptedDEK`. If the app can KMS `Unwrap` both and skips ownership checks, it decrypts cross-tenant data.

Mitigations:

- Check object ownership/authorization using verified identities.
- Bind tenant/object/format version into ciphertext **AAD**.
- Bind encrypted DEKs with KMS **encryption context** where supported.
- Never trust `tenantId`/`keyRef` merely because a client sent it.
- Segment key scopes and grants where suitable; audit cross-tenant denials.

### 11.1. Encryption Context Is Not Secret by Default

Many KMSs record context in audit logs. Never place passwords, access tokens, PII, or secrets inside context unless the provider explicitly protects it as secret.

**KMS encryption context** and **data AES-GCM AAD** are independent scopes; design their linkage explicitly rather than assuming one automatically authenticates the other.

### 11.2. Canonical AAD

If Encrypt feeds bytes:

~~~text
tenant=42|object=901|version=2
~~~

while Decrypt reorders fields, the authentication tag fails. Use a **versioned, byte-level schema encoding**—never concatenate unchecked values with ambiguous delimiters. If using JSON, treat it as canonical only with strict deterministic serialization rules.

## 12. Java 17: Designing Envelope Encryption Without Storing Plaintext Keys Beside Ciphertext

This example demonstrates a **Java JCA + KMS abstraction** architecture. The app asks a key service to mint a DEK, encrypts data with AES-GCM, and **stores only the encrypted DEK** and metadata. No fake KMS storing plaintext KEKs in the same DB is included, avoiding any misconception that a demo key store shares real KMS security boundaries.

**Note:** This is a **compilable Java 17 service template** when placed in an appropriate file, yet the **`KeyService` interface has no implementation**. Production needs a real cloud KMS/HSM SDK or vetted library enforcing `GenerateDataKey`/`Unwrap` with IAM, auditing, and encryption context. Never substitute a hardcoded KEK.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Map;

import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class EnvelopeStorageService {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int GCM_NONCE_BYTES = 12;
    private static final int GCM_TAG_BITS = 128;
    private static final int FORMAT_VERSION = 2;

    // KeyService must be implemented by a real KMS/HSM SDK.
    // KEK is never returned in plaintext to the application.
    public interface KeyService {
        GeneratedDataKey generateDataKey(
            String kekRef, Map<String, String> context
        ) throws Exception;

        byte[] unwrapDataKey(
            String kekRef, byte[] encryptedDek,
            Map<String, String> context
        ) throws Exception;
    }

    // Plaintext DEK is temporary only; never persist durably.
    public record GeneratedDataKey(
        byte[] plaintextDek,
        byte[] encryptedDek
    ) {}

    // Persisted in database/object store:
    // CONTAINS NO plaintext DEK/KEK.
    public record EncryptedRecord(
        int formatVersion,
        String algorithm,
        String kekRef,
        String tenantId,
        String objectId,
        byte[] encryptedDek,
        byte[] nonce,
        byte[] ciphertextAndTag
    ) {}

    private static Map<String, String> context(
            String tenantId, String objectId) {
        return Map.of(
            "purpose", "document-encryption",
            "tenant", tenantId,
            "object", objectId
        );
    }

    // Versioned, length-prefixed AAD format,
    // avoiding concatenation ambiguity.
    private static byte[] aad(
            String tenantId, String objectId) {
        byte[] tenant = tenantId.getBytes(StandardCharsets.UTF_8);
        byte[] object = objectId.getBytes(StandardCharsets.UTF_8);

        return ByteBuffer.allocate(
            1 + 4 + tenant.length + 4 + object.length
        ).put((byte) FORMAT_VERSION)
         .putInt(tenant.length)
         .put(tenant)
         .putInt(object.length)
         .put(object)
         .array();
    }

    public static EncryptedRecord encrypt(
            KeyService kms,
            String kekRef,
            String tenantId,
            String objectId,
            byte[] plaintext) throws Exception {

        if (kms == null || kekRef == null
                || tenantId == null || objectId == null
                || plaintext == null) {
            throw new IllegalArgumentException("Missing input");
        }

        GeneratedDataKey dataKey =
            kms.generateDataKey(
                kekRef, context(tenantId, objectId));

        if (dataKey == null
                || dataKey.plaintextDek() == null
                || dataKey.plaintextDek().length != 32
                || dataKey.encryptedDek() == null
                || dataKey.encryptedDek().length == 0) {
            throw new IllegalStateException(
                "Unexpected KMS data-key response");
        }

        byte[] nonce = new byte[GCM_NONCE_BYTES];
        RNG.nextBytes(nonce);

        try {
            Cipher cipher = Cipher.getInstance(
                "AES/GCM/NoPadding");
            cipher.init(
                Cipher.ENCRYPT_MODE,
                new SecretKeySpec(dataKey.plaintextDek(), "AES"),
                new GCMParameterSpec(GCM_TAG_BITS, nonce)
            );
            cipher.updateAAD(aad(tenantId, objectId));
            byte[] ciphertextAndTag = cipher.doFinal(plaintext);

            // Only wrapped DEK, ciphertext, and metadata are persisted.
            return new EncryptedRecord(
                FORMAT_VERSION,
                "AES-256-GCM",
                kekRef,
                tenantId,
                objectId,
                dataKey.encryptedDek().clone(),
                nonce,
                ciphertextAndTag
            );
        } finally {
            // Best-effort clear of array we control; JCE may retain
            // additional copies in memory.
            Arrays.fill(dataKey.plaintextDek(), (byte) 0);
        }
    }

    public static byte[] decrypt(
            KeyService kms,
            EncryptedRecord record,
            String authorizedTenantId,
            String authorizedObjectId
    ) throws Exception {

        // MANDATORY: service layer must authenticate identity
        // and verify user permission to read this object.
        if (kms == null || record == null
                || !authorizedTenantId.equals(record.tenantId())
                || !authorizedObjectId.equals(record.objectId())) {
            throw new SecurityException("Object scope mismatch");
        }

        if (record.formatVersion() != FORMAT_VERSION
                || !"AES-256-GCM".equals(record.algorithm())
                || record.nonce() == null
                || record.nonce().length != GCM_NONCE_BYTES
                || record.ciphertextAndTag() == null
                || record.ciphertextAndTag().length < 16
                || record.encryptedDek() == null
                || record.encryptedDek().length == 0) {
            throw new SecurityException("Invalid record format");
        }

        // Production: also bind keyRef against policy,
        // tenant, owner, and application allowlist.
        byte[] plaintextDek = kms.unwrapDataKey(
            record.kekRef(),
            record.encryptedDek(),
            context(record.tenantId(), record.objectId())
        );

        if (plaintextDek == null || plaintextDek.length != 32) {
            throw new SecurityException("Invalid DEK");
        }

        try {
            Cipher cipher = Cipher.getInstance(
                "AES/GCM/NoPadding");
            cipher.init(
                Cipher.DECRYPT_MODE,
                new SecretKeySpec(plaintextDek, "AES"),
                new GCMParameterSpec(
                    GCM_TAG_BITS, record.nonce())
            );
            cipher.updateAAD(
                aad(record.tenantId(), record.objectId())
            );
            // If tag fails, doFinal throws;
            // never return unauthenticated plaintext.
            return cipher.doFinal(record.ciphertextAndTag());
        } finally {
            Arrays.fill(plaintextDek, (byte) 0);
        }
    }
}
~~~

### 12.1. Explaining the Security Boundaries in This Example

**The application may receive a temporary plaintext DEK**, yet never receives a plaintext KEK. **Storage holds only the encrypted DEK** and ciphertext; a database reader cannot recover the plaintext DEK from the record alone if KMS unwrapping is properly gated.

**The `KeyService` layer is responsible for KEK protection**: key origin, crypto APIs, IAM grants, encryption contexts, logging, and rotation must follow the real provider. A template cannot enforce or prove all of those.

### 12.2. What Production Must Add

- Real authentication of **principal and tenant/object rights** before decrypt; a parameter named `authorizedTenantId` does not create authorization.
- **Key reference allowlists and ownership bindings**; prevent attackers from picking out-of-scope KEKs.
- Size limits on **plaintext, ciphertext, metadata, and KMS responses** against resource exhaustion.
- **Immutable/versioned** storage formats, `keyMaterialVersion`, and safe serialization.
- **System-wide nonce strategy**: e.g., fresh DEK per object or collision-free nonces designed across multi-writers and restores.
- Controls over **JVM heap dumps, swap, logs, tracing, and memory lifetimes**; `Arrays.fill` only clears owned arrays, not internal JCE copies.
- Real KMS context API syntax/formats verified bi-directionally.
- **Idempotency and retries** across `GenerateDataKey`/`Encrypt` so retries never persist mismatched `keyRef`/nonce/records.
- **Quotas, timeouts, cancellation, and fail-safe** handling during KMS outages; never fall back to hardcoded keys.
- **Authentication errors** that never leak ciphertext details or tenant-oracle info via verbose messages.
- **Observability**: correlate KMS and app audits via correlation IDs without logging plaintext DEKs or data.

### 12.3. Limits of 96-Bit AES-GCM Nonces

A random 12-byte nonce in the sample is a simple illustration with low collision odds at moderate record volumes. Still, **AES-GCM mandates unique nonces under the same DEK**. Systems with concurrent writers, huge record counts, or cloned VMs require explicit uniqueness guarantees and usage bounds.

Generating an **independent DEK per object** lowers per-key nonce-collision risk by design, yet never justifies treating nonces as optional or skipping generator/volume analysis.

## 13. Keys in RAM, Caches, and Secret Managers

Separating keys from persistent storage does not automatically resolve **runtime plaintext key copies**.

### 13.1. Plaintext DEKs in the JVM

In Java, DEKs can appear in:

- Byte arrays returned by the KMS SDK.
- `SecretKey`/`SecretKeySpec` objects or native crypto providers.
- Heap dumps, diagnostic traces, crash reports, swap, or runtime snapshots.
- Buffers accidentally serialized or logged.
- DEK caches or connection/session state.

Required controls:

1. Unwrap keys **only after checking data authorization**.
2. Minimize method scope and DEK lifetime.
3. Avoid global/static DEKs shared across tenants or process lifetimes.
4. Keep key bytes out of `String`, logs, exception messages, telemetry, and tracing.
5. Consider non-exporting APIs/key handles where appropriate.
6. Restrict production heap dumps, crash reports, and debug attachments.
7. Best-effort wipe owned byte arrays without claiming absolute JVM zeroization.

### 13.2. Should Plaintext DEKs Be Cached?

Caching lowers latency and KMS call costs, yet creates **longer-lived secret copies** and widens blast radius if the process is compromised. If data-key caching is used:

- Scope caches tightly (tenant, dataset, key version), capping TTL and max uses/bytes.
- Trigger **invalidation on revoke/rotate** or worker trust loss.
- Restrict cache read access; never share plaintext DEKs loosely across microservices.
- Never allow unbounded lifetimes or uncontrolled spilling to disk/swap.
- Evaluate provider/SDK caching libraries with clear limits.

**A denied KMS operation does not erase DEKs already cached in the app.** Cache governance is critical during incidents.

### 13.3. What Secrets Fit a Secret Manager?

A secret manager fits **HMAC secrets, API credentials, database secrets, and certain app keys** when backed by IAM, versioning, rotation, and auditing. Never assume **putting a plaintext KEK into a secret manager** equals KMS/HSM protection across all threat models. Evaluate boundaries, exportability, API access, backups, and administrators.

Whenever an app must retrieve a raw secret, that remains a **plaintext exposure point** requiring governance.

## 14. Separating Private Signing Keys from Documents and Signatures

"Separating keys from ciphertext" has a **digital-signature counterpart**: private signing keys must be protected separately from documents, digests, signatures, and public verification keys.

~~~mermaid
flowchart LR
    D["Document / digest"] --> A["Authorized signing service"]
    B["Business approval"] --> A
    A --> H["HSM/KMS Sign with private key"]
    H --> S["Signature"]
    S --> R["Document + signature + key ID + certificate"]
    P["Public key / trust store"] --> V["Verifier"]
    R --> V
~~~

- **Private key:** never belongs inside documents, document databases, or logs.
- **Signature:** not the private key; may sit alongside the document.
- **Public key/certificate:** distributable publicly through a **trusted channel**.
- **Key ID:** helps verifiers pick the right public key; not proof of identity.
- **HSM `Sign`:** blocks raw private-key export, yet does not verify business approval of signable content.

### 14.1. Do Not Conflate `Sign` with Business Approval

If a service holding HSM `Sign` accepts arbitrary inputs, compromising that service lets attackers mint **mathematically valid** signatures for unauthorized records. Bind approvals to **content/digest, approver, tenant, purpose, key version, and validity window**.

### 14.2. Compromised Private Keys Require Trust Updates

Disabling a private key in an HSM **does not stop** someone holding an exported copy from signing externally. Update verifiers/JWKS/trust stores, revoke certificates, and audit historical signatures per policy.

### 14.3. Public Keys Can Travel with Documents While Trust Remains Independent

A document may bundle a public key for convenience, yet if verifiers **blindly trust the embedded key**, attackers can self-sign with their own keys. Verifiers need an **independent trust anchor/identity source** outside untrusted documents.

## 15. Backups, Archives, and Disaster Recovery

A common failure is separating plaintext keys from the primary database while **centralized backups store both ciphertexts and plaintext key copies together**. That leaves the boundary intact only on the live path, collapsing in DR.

### 15.1. Inventory All Three Data Categories

1. **Ciphertext/encrypted DEK backups:** long-term encrypted data copies.
2. **KEK/key-material backups or recovery capability:** authorized mechanisms to restore decryption rights.
3. **Metadata and configurations:** key references, key versions, policies, trust/credential settings.

Losing **both the KEK and its recovery path** leaves encrypted DEKs unwrappable even with complete database backups.

### 15.2. Separating Backup and Recovery Authority

| Backup Design | Risk | Control |
|---|---|---|
| DB snapshot and plaintext KEK backup in same bucket | Single bucket breach yields both key and ciphertext | Never keep plaintext KEKs with data; separate scopes |
| Single KEK instance with no recovery policy | KMS outage/destruction causes data loss | Provider-aligned DR plan, multi-region where supported |
| One operator holds full recovery key authority | Abuse of recovery paths | Dual control/split knowledge where suitable, auditing |
| Encrypted DEKs backed up while `keyRef`/version lost | Cannot identify unwrapping KEK | Backup metadata schemas and key inventory |
| Cross-region replication out of sync with key availability | Ciphertexts present without usable KEK | Test restores across regions, versions, and IAM |

### 15.3. Restore Drills Matter More Than Green Backup Dashboards

A meaningful restore test proves:

- Records, encrypted DEKs, and exact key references/material versions can be located.
- Standby-region KMS/HSM holds **valid key material or recovery paths** to unwrap.
- Recovery principals hold approved IAM grants without broad standing access.
- AAD, nonces, tags, and format versions reconstruct accurately.
- Restored data preserves **integrity** and matches tenant/object scope.
- No plaintext KEKs/DEKs leak into unvetted support tools.
- Audits record recovery operations, actors, and decisions.

**Backup success does not guarantee restore success** if key material was destroyed or KMS permissions drifted.

## 16. Rotating KEKs and DEKs When Keys Are Separated from Ciphertext

### 16.1. Planned KEK Rotation

Under envelope encryption, transitioning from KEK v1 to v2 involves:

1. Generate KEK v2 in KMS/HSM with proper key policy and owner.
2. Wrap **new DEKs** using KEK v2.
3. For older DEKs, **unwrap/rewrap** via an approved mechanism if required.
4. Update encrypted DEK/`keyRef`/`materialVersion` atomically.
5. Verify historical/backup decryption and prevent producers from using KEK v1 for new writes.
6. Retire KEK v1, retaining limited historical unwrap rights while dependencies remain.
7. Destroy only after inventory/retention/restore checks clear.

**When DEKs remain uncompromised**, rewrapping DEKs suffices for planned KEK rotation without re-encrypting bulk data.

### 16.2. DEK Rotation

Changing DEKs generally requires **re-encrypting data** under fresh DEKs and compliant nonces/tags/AAD. Replacing the outer wrapped DEK **does not change the DEK** encrypting the ciphertext.

### 16.3. Compromise Response Differs from Routine Rotation

If a plaintext DEK leaked, rewrapping it under a new KEK **does not** neutralize the adversary's copy. Evaluate **replacing DEKs and re-encrypting data**, alongside assessing historical exposure.

If a plaintext KEK leaked, adversaries may hold the KEK plus previously captured encrypted DEKs; late rewrapping does not protect historical data they already copied. Scope the blast radius and replace at-risk DEKs.

### 16.4. Avoid Deleting Keys Before Migration Completes

KMS state `PENDING_DELETION` does not equal completed destruction. Never mark `DESTROYED` before provider confirmation or while encrypted DEKs/backups remain dependent. Separating keys from data stores enables **controlled destruction**, while carrying the **risk of permanent data loss if deleted mistakenly**.

## 17. Crypto-Shredding: Destroying Keys to Render Data Unreadable

**Crypto-shredding** renders encrypted data unrecoverable by destroying **the only key material capable of decrypting it**, rather than overwriting every ciphertext byte.

It is defensible only when:

- Data was encrypted with DEKs/KEKs of sound origin and algorithms.
- No **plaintext key copies**, plaintext data, or alternate recovery paths remain.
- No standby KEKs/DEKs, exported keys, or caches still decrypt outside the destruction scope.
- All relevant encrypted DEKs in backups lie within policy scope.
- Key scope does not cover data of other tenants/objects that must be retained.
- Provider/backup controls supply authoritative evidence of key material destruction.

**Never destroy a shared KEK to erase one tenant's data if that KEK protects other tenants' DEKs.** Per-object/per-tenant DEKs and scoped destruction workflows may be necessary.

### 17.1. Deleting Key References Is Not Crypto-Shredding

Removing a `keyRef` from a registry while the KEK stays active leaves key material or copies capable of decryption. Destruction must occur **at the boundary actually holding key material**, with verification and auditing.

### 17.2. Leaked Key Copies Cannot Be Remotely Revoked

Disabling/deleting keys in KMS cannot wipe KEKs/DEKs an attacker already downloaded. Crypto-shredding cannot undo prior confidentiality loss.

## 18. Multi-Region, Replicated Storage, and Key Availability

When ciphertext replicates to another region, ask **whether the decryption path in that target region is available and policy-compliant**.

- Does the provider support multi-region keys, replica keys, or import/recovery?
- Are key IDs/versions and encryption contexts compatible?
- Are dedicated IAM grants provisioned for DR roles and workloads per region?
- Does disabling/revoking an old key in one region propagate as designed?
- Do storage snapshots and encrypted DEKs carry complete metadata across copies?
- If a KMS region goes down, does the system fail safe or fall back to an unapproved path?

**Never copy plaintext KEKs across regions via ad hoc scripts just to fix DR.** For high availability, use verified provider-supported replication/recovery models paired with SoD and auditing.

### 18.1. Eventual Consistency and Caching

During rotation/revocation, applications may hold stale DEK caches or alias mappings. Monitor:

- Are writers still using old key versions?
- Do readers handle historical encrypted DEKs per policy?
- Are key/material versions and operation revisions updated?
- Which caches need invalidation, and are any services offline?
- Has the provider genuinely blocked operations across all execution paths?

Never treat registry updates or event ACKs as proof every client migrated.

## 19. Logging, Auditing, and Forensic Evidence

Separating keys from ciphertext requires **verifiable evidence** of proper usage, not just architecture diagrams.

Illustrative event:

~~~json
{
  "eventType": "KMS_DATA_KEY_UNWRAP",
  "operationId": "crypto-op-901",
  "keyRef": "kms/prod/orders-kek",
  "keyMaterialVersion": "v7",
  "actor": "orders-service-prod",
  "tenantRef": "tenant-42",
  "objectRef": "invoice-901",
  "reason": "AUTHORIZED_READ",
  "providerResult": "SUCCESS",
  "occurredAt": "2026-11-28T04:00:00Z"
}
~~~

Illustrative format only, not every KMS's default payload. Depending on privacy policies, object/tenant references may require pseudonymization or restricted log access.

### 19.1. Questions Audits Should Answer

1. Who created/activated/rotated/revoked KEKs and DEKs?
2. Who received `Unwrap`/`Decrypt` grants and why?
3. Are there anomalous KMS calls by principal, region, workload, or tenant?
4. Which `keyRef`/material version decrypted which objects?
5. Were policies/grants altered near incident timestamps?
6. Where might plaintext key copies live (caches/heap/logs/backups)?
7. On key destruction, is there provider evidence and dependency clearance?
8. During restores, was KMS invoked under proper DR permissions?

### 19.2. What Never to Log

**Never log plaintext DEKs/KEKs, private signing keys, HMAC secrets, RNG seeds, active bearer tokens, or sensitive plaintext** for debugging. One log holding a raw key destroys storage separation despite sound KMS architecture.

### 19.3. Audits Require Independent Protection

If a KMS operator can decrypt data and then delete KMS audit events, traceability collapses. Enforce separation of duties, retention, complete log coverage, monitoring, and independent control boundaries. Never conclude "no unauthorized Decrypt occurred" merely because **no logs appeared** if log collection lacks full coverage.

## 20. Migrating Legacy Systems Storing Plaintext Keys Beside Ciphertext

Suppose an application previously stored plaintext AES keys alongside ciphertext in the same DB. Simply adding an `encryptedDek` column and dropping the plaintext column **does not prove data is safe**:

- Old backups, replicas, WALs, archives, and logs may still hold plaintext keys.
- DEKs may have been copied to CI, images, exports, or other services.
- If one key encrypted many records, blast radius is broad.
- Botched nonce/AAD/`keyRef` migration can break decryptability.
- Legacy credentials may still expose raw keys.

### 20.1. Migration Playbook

~~~mermaid
flowchart TD
    A["Inventory data, key sources, backups"] --> B["Assess old key exposure"]
    B --> C["Stand up KMS/KEK, IAM, owner, audit"]
    C --> D["Prepare schema + key versions"]
    D --> E{"Risk old plaintext DEK leaked?"}
    E -->|No, with evidence| F["Wrap old DEK under KEK per policy"]
    E -->|Yes or unknown| G["Generate new DEK + re-encrypt"]
    F --> H["Verify metadata/tag/AAD"]
    G --> H
    H --> I["Test decrypt and restore"]
    I --> J["Cut over readers/writers, block legacy"]
    J --> K["Handle plaintext key copies per retention"]
    K --> L["Audit, monitor, incident review"]
~~~

Operational workflow:

1. **Inventory** tables, objects, backups, key formats, tenants, readers/writers, caches, and IAM.
2. **Classify legacy material:** if exposed or weakly generated, **replace DEKs and re-encrypt** rather than merely wrapping old keys.
3. **Provision KMS/HSM** with securely generated KEKs, owners, key usages, non-exportability where supported, IAM, and auditing.
4. **Design schema v2** with encrypted DEKs, nonces/tags, `keyRef`/version, and AAD version.
5. **Batch migrate** with idempotency, checkpoints, AEAD tag checks, and optimistic locking against concurrent writes.
6. **Test** readbacks, integrity, backup restores, multi-tenant authorization, and legacy consumers.
7. **Cut over** all writers/readers; halt new writes in the legacy format.
8. **Clean up plaintext key paths** across DBs, CI, source, configs, caches/logs/backups per retention rules.
9. **Record residual risk:** ciphertexts decrypted prior to migration cannot be made "secret again" merely by changing keys.

### 20.2. Concurrent Writes and Retries

If the app keeps writing during migration, manage revisions/optimistic locking, format versions, and key versions. A **dual-read, single-write** strategy reduces risk, provided mixed formats never write without explicit version markers. Encryption retries must never reuse nonces under the same DEK.

**Never revert production code to plaintext keys during KMS faults.** Use fail-safe handling or pre-approved DR mechanisms.

## 21. Case Study A: Stolen Database Backup

A payment platform stores records using envelope encryption:

- Each object gets a random DEK; data encrypted via AES-GCM.
- Encrypted DEKs, ciphertexts, nonces, and tags are backed up together.
- KEK stays in KMS; no plaintext KEK exists in snapshots.
- Database backup readers lack KMS `Decrypt` grants.
- KMS usage is audited against workload identities.

### 21.1. What Is Protected?

The attacker holding the database snapshot **lacks raw DEKs and automatic unwrap capability**. Risk drops dramatically compared to storing plaintext keys inside backups.

However, incident responders must never stop at "AES-256 so nothing leaked." Check:

1. Did the snapshot contain plaintext tables/logs or debug-logged DEKs?
2. Were key material/backup keys stored alongside the stolen dump?
3. Were IAM credentials permitting `Unwrap` also exposed?
4. Were key generation, nonces, and algorithms sound?
5. Does snapshot metadata leak PII or sensitive information?
6. Is audit coverage sufficient to spot anomalous KMS calls?

### 21.2. If the Application Principal Is Also Compromised

Attackers can invoke KMS `Unwrap`/`Decrypt` as that principal. Revoke credentials/grants, audit which encrypted DEKs or records were accessed, inspect logs, and rotate keys/re-encrypt per scope.

**Separating keys from storage mitigates storage-only threats, not combined storage + KMS-access compromises.**

## 22. Case Study B: Cross-Tenant Decryption Oracle

A multi-tenant app stores records:

~~~text
tenant=alpha / object=invoice-123
encryptedDEK=...
ciphertext=...
keyRef=shared-kek
~~~

A buggy API lets clients submit **`encryptedDEK`, `keyRef`, and `ciphertext`** directly, and the server calls KMS `Unwrap` using a role authorized across all tenants.

**Problem:** key material is separated from the DB, yet the server acts as a **decryption oracle** because it fails to verify data ownership.

### 22.1. Remediation Design

1. Authenticate user and derive tenant from verified identity.
2. Verify read permission for the object against server-managed records.
3. Read `encryptedDEK`/`keyRef` from the validated DB record, never trusting arbitrary client payloads.
4. Bind tenant/object/format/purpose in **AAD** and verify tags.
5. Bind KMS encryption context where supported.
6. Partition IAM key scopes/grants by tenant/domain or approved policy.
7. Audit cross-tenant denials and invalid KMS calls.
8. Test whether principals can swap `keyRef` to bypass scope.

**Shared KEKs are not inherently wrong**, yet widen blast radius and complicate per-tenant crypto-shredding. Evaluate sharing against data sensitivity and deletion obligations.

## 23. Case Study C: Backups Still Hold Ciphertext After KEK Destruction

Operations backed up **ciphertexts and encrypted DEKs** completely. Later, KEK v1 was `ScheduleDelete`d and destroyed because "we rotated to v2." Many archives still held DEKs wrapped only under KEK v1.

During recovery:

~~~text
Restore database backup: SUCCESS
Read encrypted DEK: SUCCESS
KMS Unwrap under KEK v1: FAIL (key material no longer exists)
Recover plaintext: FAIL
~~~

**Lesson:** data backups and key backup/recovery capability are **two halves of one recovery design**.

Before destroying any KEK:

- Inventory dependent encrypted DEKs, objects, archives, and backups.
- Rewrap DEKs under the new KEK while permissions and material still exist.
- Test realistic restores using approved DR privileges.
- Check cryptoperiods: **originator-use period** may have expired while **recipient-use period** remains necessary for historical `Decrypt`/`Unwrap`.
- Never confuse `ScheduleDelete` with `DESTROYED`; await provider confirmation.
- Never copy plaintext KEKs via manual scripts to uncontrolled locations "just for backup."

Once a random KEK is destroyed without a recovery path, you cannot reconstruct it from a hash of `keyRef`.

## 24. Testing Matrix for Separating Keys from Ciphertext

| Test Scenario | Expected Result |
|---|---|
| Inspect database records | Only ciphertext, encrypted DEK, and metadata; zero plaintext DEK/KEK |
| Read-only DB principal calls KMS `Unwrap` | Denied by IAM/key policy |
| KMS operator attempts to read business data out of scope | Denied by storage/business authorization |
| Encrypt workload calls `ScheduleDelete` or `ChangeKeyPolicy` | Blocked and audited |
| Attacker flips one byte in ciphertext | AES-GCM tag verification fails |
| Authentication tag modified | Returns no plaintext |
| AAD-bound `tenantId`/`objectId` modified | Tag mismatch or business authz denial |
| Swapped `encryptedDEK` from another tenant | Rejected by KMS context or business scope |
| Changed `keyRef` to out-of-scope KEK | Blocked by IAM/key policy/allowlist |
| Changed algorithm to non-allowlisted value | Rejected; no fallback to weak encryption |
| Repeated nonce under same DEK | Caught or prevented by tests/design |
| Multi-writer/multi-region | Zero nonce collisions; accurate key versions recorded |
| KMS quota/outage | Fails safe without falling back to hardcoded master keys |
| Retry encryption after timeout | Never persists mismatched nonce, DEK, `keyRef`, or ciphertext |
| Plaintext DEK in logs/heap dumps | Security controls limit exposure and alert if logged |
| DEK cache post-revocation | Cache invalidation/usage bounds take effect |
| KEK rotated while DEK uncompromised | Rewrap and restore tests pass |
| Compromised DEK only rewrapped | Review mandates evaluating DEK replacement/re-encryption |
| KEK v1 still referenced by archived encrypted DEKs | Destruction guard blocks deletion |
| Cross-region backup | Proper key access/recovery exists and decryption verifies |
| Private signing key embedded inside document | Design rejected |
| Verifier trusts arbitrary document-attached public key | Trust policy blocks |
| KMS key disabled while client caches DEK | Detects lingering cache usability |
| `DeleteKey` only scheduled | Never marked `DESTROYED` prior to provider confirmation |
| Audit key usage | Logs actor/`keyRef`/version/result without plaintext secrets |
| Migration from plaintext key column | Verified backups, schemas, readbacks, IAM, cutover |
| Crypto-shred tenant A under shared KEK | Does not destroy key needed by tenant B |

Testing requires **negative access tests**, not merely encrypt/decrypt round-trips. A successful decrypt never proves IAM, KMS, metadata bindings, backups, and separation are sound.

## 25. Common Mistakes

| Mistake | Impact | Fix |
|---|---|---|
| Plaintext AES key next to ciphertext | Storage leak exposes both data and key | Wrapped DEKs + KEKs in separate trust boundaries |
| Thinking encrypted DEKs must always be physically separated | Overcomplicates storage unnecessarily | Understand envelope encryption properly |
| Base64-encoding keys and calling them encrypted | Keys remain exposed | Use vetted key wrapping / AEAD |
| Plaintext KEKs stored in the same backup | Breaks security boundary | Separate key backups/recovery |
| Keys in source or images | Secrets scattered across artifacts | Provision/generate via proper KMS/vault |
| Two files sharing identical ACLs/admins | Single credential reads both | Separate permissions and effective access |
| Separating DB and KMS with overly broad IAM | KMS abused as a decryption oracle | Least privilege/SoD/monitoring |
| Treating `keyRef` as an authorization token | Lets users invoke out-of-scope keys | Business authorization + KMS policy |
| Trusting client-supplied `tenantId` | Cross-tenant decryption | Authenticate principals and object ownership |
| Omitting metadata from AAD/context | Enables data substitution | Canonical AAD + KMS context where supported |
| Fixed/repeated GCM nonces | Breaks confidentiality/integrity | Unique nonces per DEK |
| Skipping tag verification | Accepts tampered data | AEAD verify before returning plaintext |
| Unbounded DEK caching | Prolongs plaintext key exposure | TTL/scope/usage caps + revocation handling |
| Logging DEKs during debugging | Leaks secrets outside KMS | Log metadata, key versions, and operation IDs |
| Rotating aliases without changing key material | Fails to mitigate material exposure | Generate fresh material and cut over |
| Rewrapping exposed DEKs | Does not neutralize attacker's DEK copy | Replace DEKs/re-encrypt per incident |
| Destroying KEK before migrating encrypted DEKs | Loses historical data | Dependency inventory + restore drills |
| Backing up ciphertexts only | No unwrap path during DR | Design data + key recovery together |
| Recording only alias/`latest` `keyRef` | Loses historical key versions | Version metadata aligned with provider |
| Deleting public signing keys alongside private keys | Breaks historical verification | Retain public keys/certificates per policy |
| Trusting document-embedded public keys immediately | Attackers self-sign with rogue keys | Independent trust chains/issuer authorization |
| Confusing scheduled deletion with destruction | Misreports key state | Provider readback + auditing |

## 26. Self-Check Questions

**Question 1.** Does separating keys from ciphertext mean encrypted DEKs cannot be stored with ciphertext?

**Answer:** No. Wrapped/encrypted DEKs can live beside ciphertext; plaintext DEKs/KEKs and `Unwrap` rights must reside behind a separate trust boundary.

**Question 2.** Why does Base64 not protect an AES key?

**Answer:** Base64 is merely an encoding. Anyone holding the string can decode the raw key bytes.

**Question 3.** If a database backup leaks while the KEK stays in KMS, is data guaranteed unexposed?

**Answer:** Not unconditionally. Confirm no plaintext exists in other columns/logs, no keys/credentials leaked, and encryption/IAM are sound. Still, ciphertext and encrypted DEKs alone are generally insufficient to unwrap.

**Question 4.** Does non-exportability in KMS stop API misuse?

**Answer:** No. Principals holding `Unwrap`/`Decrypt` rights can still ask KMS to process unauthorized data.

**Question 5.** Must nonces and tags be kept secret like DEKs?

**Answer:** Usually no. Nonces must stay unique per DEK in AES-GCM; tags must always be verified.

**Question 6.** Is a key ID a password unlocking ciphertext?

**Answer:** No. A key ID is a reference; IAM and business authorization govern access.

**Question 7.** Why does AAD not replace checking whether a user is authorized to read an object?

**Answer:** AAD protects the integrity of bound metadata; it does not determine whether a user has data permissions.

**Question 8.** Is KMS encryption context identical to data ciphertext AAD?

**Answer:** Not automatically. They can belong to two separate operations; applications must design their linkage explicitly.

**Question 9.** Why does auditing effective permissions matter more than role names?

**Answer:** A principal lacking direct `Decrypt` might grant itself access via `ChangeKeyPolicy`, `CreateGrant`, or `AssumeRole` if unchecked.

**Question 10.** Does planned KEK rotation require re-encrypting all data?

**Answer:** Not necessarily. If DEKs are uncompromised, rewrapping DEKs can suffice.

**Question 11.** If a plaintext DEK leaks, is rewrapping enough?

**Answer:** No. Adversaries holding the DEK can still decrypt old ciphertexts; evaluate replacing DEKs/re-encrypting and assessing exposed data.

**Question 12.** Can an old KEK be destroyed immediately once an alias points to a new version?

**Answer:** No. Historical encrypted DEKs and backups may still depend on the old KEK.

**Question 13.** Is splitting key and ciphertext into two files enough?

**Answer:** Not if both share read permissions, backups, or admins. Separate authorization and key-material boundaries are needed.

**Question 14.** Can a private signing key be stored inside a document next to its signature?

**Answer:** No. Signatures and public keys may accompany documents; private keys must remain inside a separate protection boundary.

**Question 15.** Why does a public key attached to a document fail to prove a trusted signer?

**Answer:** An attacker can generate their own key pair and self-sign. Verifiers need an independent identity/trust source.

**Question 16.** Does `Arrays.fill` guarantee every copy of a plaintext DEK in the JVM vanishes?

**Answer:** No. Libraries, providers, or the heap may retain copies; wiping arrays is best-effort only.

**Question 17.** When is crypto-shredding defensible for making ciphertexts unreadable?

**Answer:** When the required decryption material is genuinely destroyed with zero remaining copies, recovery paths, or out-of-scope plaintext. If an adversary already holds the key, their copy cannot be remotely destroyed.

## 27. Implementation Checklist and Key Takeaways

Before claiming a system **separates keys from ciphertext** securely, verify:

- **Inventory:** are datasets, ciphertexts, encrypted DEKs, backups, key IDs/versions, owners, and tenants mapped?
- **Storage:** are plaintext DEKs/KEKs kept out of ciphertext stores, shared permissions, backups, and logs?
- **Envelope:** are wrapped DEKs wrapped properly and KEKs protected in a KMS/HSM or separate trust domain?
- **Key generation:** are DEKs/KEKs generated via CSPRNG/KMS rather than predictable keywords/tenant IDs?
- **IAM:** do storage readers lack `Unwrap`, and do KMS operators lack business data reads?
- **Effective permissions:** have `AssumeRole`, `CreateGrant`, `ChangeKeyPolicy`, and self-escalation paths been reviewed?
- **Business authz:** are user/tenant/object permissions verified prior to calling KMS `Decrypt`?
- **Metadata integrity:** are `keyRef`, version, algorithm, tenant, object, and purpose checked and bound in AAD?
- **AEAD:** are GCM nonces unique per DEK, tags always verified, and AAD schemas/versions stable?
- **Runtime:** are plaintext DEKs short-lived, unlogged, bounded in caches, with heap dumps/snapshots protected?
- **Auditing:** do logs capture actor, outcome, `keyRef`/version, KMS operation, and correlation ID without key bytes?
- **Backup/DR:** are both encrypted DEKs and key recovery present, with realistic restores tested?
- **Rotation:** are KEK rewrapping and DEK re-encryption distinguished, with accurate key material/versions?
- **Revocation:** do KMS/IAM denials, DEK cache invalidation, and trust propagation (for signing keys) work?
- **Multi-tenancy:** are cross-tenant oracles, shared-KEK blast radii, and encryption contexts checked?
- **Migration:** are legacy plaintext key columns, backup copies, and residual risks handled?
- **Destruction:** are KEKs preserved while dependent encrypted DEKs exist, with real provider confirmation upon deletion?
- **Testing:** are negative IAM, tampered AAD/tag, KMS outage, retry, nonce, multi-region, and rollback tests run?

**Key takeaway:** **Separating keys from ciphertext** places **cryptographic secrets and key-usage authority** behind a different protection boundary from data storage. Under **envelope encryption**, ciphertext can sit beside **encrypted DEKs, nonces, tags, and key references**, yet **plaintext DEKs/KEKs must never leak simply because a principal can read storage**. Meaningful separation combines **KMS/HSM, IAM, business authorization, AEAD/AAD, key inventory, backup/restore, rotation, revocation, destruction, and auditing** across the entire key lifecycle.
