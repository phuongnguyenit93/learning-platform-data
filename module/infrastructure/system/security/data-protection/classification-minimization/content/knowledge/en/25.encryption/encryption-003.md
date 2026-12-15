# Encryption at Rest – Protecting Stored Data and Keys Across the Lifecycle

**Encryption at rest** is the practice of transforming readable information (plaintext) into encrypted data (ciphertext) when it is written to storage media: disks, volumes, database tables, object storage, backups, snapshots, temporary files, or certain derived copies. Only authorized components possessing the appropriate key material can decrypt and use the information.

For example, an e-commerce platform stores support tickets containing user names, contact numbers, complaint descriptions, and identity document photos. If a system disk or snapshot is stolen, encryption at rest can prevent parties without the keys from reading the contents. However, **a service with valid query and decryption permissions can still return excess data via an API, log plaintext, or send entire files to third parties**. Storage encryption protects one defined boundary; it does not replace authorization, purpose limitation, or data minimization.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, this lesson belongs to the **Encryption** chapter and ties encryption to decisions regarding **inventory, sensitivity classification, collection/processing/storage/access/sharing minimization, masking, retention, deletion, and protecting logs, backups, copies, and test data**. The core question is not merely "is database encryption turned on?", but **which data is encrypted at which layer, who can decrypt it, how keys are managed, and which copies remain readable**.

> **Central principle:** encryption at rest is a **confidentiality safeguard for data while stored**; it does not turn personal data into anonymous data, does not prove collection is necessary, and does not fulfill retention/deletion obligations on its own. Actual protection depends on the **threat model, decryption boundaries, key lifecycle, access permissions, and real copy footprint**.

## 1. What Problem Does Encryption at Rest Solve?

When data is stored as plaintext, anyone obtaining a copy of a file, database, or disk can read the contents without going through application APIs. Encrypting at rest adds a barrier: **ciphertext alone is insufficient to recover plaintext without the required key material or an exploitable decryption path**.

### Illustrative Scenarios

| Scenario | How Does Encryption at Rest Help? | What It Does Not Prevent on Its Own |
| --- | --- | --- |
| Disk removed and read offline | Full-disk/volume encryption can protect contents if keys are uncompromised | Keys stored on the same disk or a mounted, unlocked device under privileged access. |
| Database snapshot falls into unauthorized hands | TDE/storage encryption can prevent direct snapshot reading | Someone obtaining KMS/decrypt permissions or an unencrypted snapshot. |
| Object file copied from storage | SSE or client-side encryption can protect ciphertext | Object GET permission paired with valid decrypt call privileges. |
| A developer has SELECT on an entire active table | Field-level encryption can restrict viewing certain fields if keys are separated | If the developer can also call a decrypting service or read plaintext logs. |
| Backup is stolen | Backup encryption limits data readability | Broadly privileged backup keys, plaintext exports, restore services, and caches. |
| Attacker compromises an app account with data read rights | Can limit impact if keys/decryption are separated and scoped | Disk/TDE encryption typically does not block valid SELECTs or API paths. |
| Data written to debug logs in plaintext | Log storage encryption protects the underlying disk | Authorized log readers still see values; logs remain an out-of-purpose copy. |

**First determine what an adversary can control:** disk copies, object buckets, backups, database accounts, service identities, KMS permissions, running processes, or the application itself. Encryption effectiveness varies sharply across each threat.

## 2. Distinguishing At Rest, In Transit, and In Use

Three processing stages generally require different controls:

| Stage | Where Is the Data? | Typical Controls |
| --- | --- | --- |
| **At rest** | Disks, objects, DB files, backups, archives, snapshots | Storage/TDE/file/application-level encryption, key management. |
| **In transit** | Service connections, APIs, queues, replication networks | TLS/mTLS, endpoint authentication, integrity, preventing misdelivery. |
| **In use** | Process memory, CPU, query engines, UI/API responses | IAM, authorization, process isolation, minimization, logging controls; specialized memory-protection techniques if warranted. |

A system using TLS and volume encryption **still must decrypt** for business processing. When an application runs a SELECT, reads an OCR file, executes an AI model, or sends an SMS, plaintext may reside in RAM, serialization buffers, traces, or responses. **Encryption at rest does not protect the entire in-use stage.**

Concrete example:

~~~text
Browser --TLS--> support-api --authorized read--> storage ciphertext
                           |
                           +-- decrypt inside permitted processing zone
                           +-- field projection / policy / masking
                           +-- minimal response over TLS

If support-api logs plaintext or sends full data to analytics:
  encryption at rest cannot prevent the over-sharing flaw.
~~~

Do not claim "end-to-end encryption" if an intermediary application actively decrypts and can read content. The term end-to-end encryption applies only when it is clear **which two endpoints hold keys and who in between lacks decryption capability**.

## 3. Implementation Layers for Encryption at Rest

Encryption can occur at multiple layers. Selecting the layer depends on the adversary to counter, processing architecture, and operational privileges.

| Layer | Unit of Protection | Advantages | Primary Limitations |
| --- | --- | --- | --- |
| **Full-disk/volume encryption** | Device or volume/block | Protects against offline device/volume theft; typically transparent to apps | Once the volume is unlocked and processes hold read rights, data appears as plaintext. |
| **File-level encryption** | A file or set of files | Can separate permissions/keys by file or directory | Requires managing metadata, renames/copies, keys, and temp plaintext. |
| **Database TDE** | Datafiles, tablespaces, logs/backups per DBMS | Minimal SQL app changes; defends against direct DB file access | DB engine and authorized query users still read plaintext; logs/temp/exports vary by product. |
| **Storage server-side encryption (SSE)** | Objects/blobs encrypted by storage service | Integrated with storage; supports service key management | Storage can decrypt on authorized requests; GET and decrypt permissions are critical. |
| **Application/field-level encryption** | Columns/fields/payloads prior to saving | Separates plaintext from DB operators and narrows key scope by purpose | Complicates queries/indexing, key lifecycles, schemas, decrypt services, and search. |
| **Client-side encryption** | Payloads encrypted before reaching storage/provider | Reduces provider ability to read content if provider lacks keys | App/client must manage keys; processing, sharing, and recovery are harder. |
| **Backup/archive encryption** | Snapshots, dumps, long-term archives | Reduces offline copy risk | Secure only if keys and restore permissions are also governed. |

**Enabling two encryption layers does not automatically double effectiveness** if the same actor can read plaintext at both or controls the keys for both. What matters is whether the protection layers establish **genuinely distinct permission boundaries** against the threat model.

### Trust Boundary Differences Example

- Database TDE helps protect DB disks/snapshots, yet **users with SQL SELECT access still see readable values**.
- App-level field encryption ensures DB operators see only ciphertext for sensitive fields **if the app does not co-locate DEKs and decrypt rights**, and avoids leaking plaintext into query logs.
- Client-side encryption can prevent storage providers from reading content **if the provider possesses neither keys nor a decryption path**, though key loss can make data unrecoverable.

## 4. Threat Modeling Before Selecting Encryption Layers

Ask: "Which asset could be taken, where are the keys, and what permissions does the attacker hold?"

| Threat Scenario | Appropriate Controls | Residual Risks to Evaluate |
| --- | --- | --- |
| Employee laptop stolen | Full-disk encryption, screen lock, device management | Unlocked machine, credentials, synced folders, key recovery. |
| Object snapshot stolen | Storage encryption and separated KMS permissions | Credentials capable of reading/decrypting, metadata, other plaintext copies. |
| DB admin must not read highly sensitive fields | App-level field encryption, key access separated from DB roles | App impersonation, privileged service logs, indirect inference queries. |
| Vendor only needs to process part of a document | Data minimization + client/app-side encryption for needed regions | Which plaintext parts vendor receives, purpose, retention. |
| Backup repository compromised | Backup encryption with separated keys/roles, restricted restores | Attacker might obtain backup keys or restore into an attacker-controlled environment. |
| Ransomware hits production app | Immutable/segmented backups, least privilege, anomaly detection | Data-at-rest encryption does not stop authorized processes from encrypting/deleting data. |
| Debug logs contain secrets | Stop logging secrets, redaction, structured logging | Encrypting log storage does not prevent authorized log readers from seeing plaintext. |
| Retention-expired data in cold archive | Retention governance, deletion, and key lifecycles | Encryption alone does not satisfy requirements to dispose of unneeded data. |

**Do not select technology solely by data label.** Two CONFIDENTIAL datasets with different decryption flows, recipients, copy counts, and obligations may need very different designs.

## 5. Fundamental Cryptography: Plaintext, Ciphertext, Keys, and Integrity

An appropriate encryption mechanism requires at least:

- **Plaintext:** data before encryption—a field, file, or record.
- **Encryption key:** secret material governing encryption/decryption operations.
- **Ciphertext:** stored output unreadable without the key.
- **Nonce/IV or tweak:** algorithm/mode-dependent value that must strictly obey its rules.
- **Authenticated Additional Data (AAD), if using AEAD:** metadata authenticated without requiring encryption.
- **Authentication tag, if using AEAD:** detects tampering with ciphertext/AAD, wrong keys, or forgery.
- **Algorithm/key version metadata:** identifies format and key reference needed for proper decryption; contains no secrets.

### Confidentiality Does Not Equal Integrity

Some encryption modes provide confidentiality only and fail to detect deliberate modification. For **application-level payloads**, prefer **authenticated encryption with associated data (AEAD)** where suitable, such as AES-GCM or an AEAD standardized by the organization and supported by libraries.

**AES-XTS** is commonly used for sector/disk encryption per storage design, yet XTS itself provides no authenticated integrity check for individual application records. Never replace AES-GCM with AES-XTS for sensitive JSON/files just because both names begin with AES.

### Cryptographic Mistakes to Avoid

1. Never design custom encryption algorithms or replace standard libraries with ad-hoc transformations.
2. Never use ECB for data with repeating patterns; never use unauthenticated modes in contexts requiring integrity without an appropriate integrity layer.
3. Never reuse nonces in AEAD modes requiring nonce uniqueness under the same key, especially AES-GCM.
4. Never store plaintext keys alongside ciphertext under equivalent access permissions and claim boundary separation.
5. Never use user passwords directly as AES keys; password-based encryption requires a proper KDF and dedicated threat model.
6. Never put plaintext, secrets, or keys into logs, exceptions, or URLs.
7. Never skip authentication tag checks to "try reading the data anyway" when decryption fails.
8. Never treat encryption as proof the caller is authorized to process data: **authorization remains mandatory**.

## 6. Envelope Encryption: DEK and KEK

**Envelope encryption** separates the key encrypting data (**DEK – Data Encryption Key**) from the key protecting the DEK (**KEK – Key Encryption Key**, usually inside KMS/HSM). Large payloads are encrypted using a DEK, while the DEK is wrapped/encrypted under a more tightly governed KEK.

~~~text
KMS/HSM:
  Managed and protected KEK (key-encryption key)

Per approved object or scope:
  DEK -> encrypt payload -> ciphertext
  KEK -> wrap DEK -> wrappedDEK

Stored object:
  ciphertext
  nonce / tag / AAD metadata
  wrappedDEK
  keyRef / algorithmVersion

Do not store plaintextDEK inside the object.
~~~

### Write Flow

1. Application is authorized to encrypt for the asset and purpose.
2. Generate DEK with cryptographic quality via trusted library/KMS; define DEK scope.
3. Encrypt plaintext using an approved algorithm/mode and compliant nonce.
4. Wrap DEK under KEK in KMS/HSM with appropriate context if platform-supported.
5. Write only ciphertext, wrappedDEK, and minimal metadata to storage.
6. Clear plaintext/DEKs from temporary buffers within runtime capabilities; never log them.

### Read Flow

1. PEP verifies principal, action, resource, tenant, purpose, and label **before decrypting**.
2. Fetch ciphertext and wrappedDEK per storage permissions.
3. Authorized service identity requests appropriately scoped DEK unwrap/decrypt from KMS.
4. Verify keyRef, AAD, nonce, and authentication tag; on mismatch, **fail closed**.
5. Use plaintext strictly within the authorized zone and duration needed.
6. Apply projection/masking before returning data; log reference audits, never plaintext.

**Note:** some models have KMS generate DEKs and return only wrapped DEKs, or use crypto services/HSMs to avoid bringing keys into app processes. Concrete designs depend on product capabilities and threat model requirements.

## 7. Read/Write Boundary and Decryption Permission Diagram

~~~mermaid
flowchart TD
    U["Authenticated user / service"] --> API["API + PEP: role, tenant, purpose, data label"]
    API --> PDP["Policy decision: ALLOW / DENY / UNKNOWN"]
    PDP -->|Not permitted| X["DENY + audit metadata"]
    PDP -->|ALLOW with obligations| APP["Application crypto boundary"]
    APP -->|Encrypt with DEK| ENC["Ciphertext + nonce/tag/AAD metadata"]
    APP -->|Wrap/unwrap DEK| KMS["KMS/HSM: KEK and key policy"]
    ENC --> STORE["DB / object / archive / backup"]
    STORE -->|Authorized read| APP
    APP --> MASK["Field allowlist + masking / action API"]
    MASK --> OUT["Only needed data to recipient"]
    APP --> AUDIT["Log keyRef, decisionRef, outcome - no plaintext"]
    STORE --> COPIES["Snapshot / replica / export"]
    COPIES --> REVIEW["Inventory labels, permissions, keys, retention"]
~~~

In this model, **a service holding decrypt permissions** is a strong security boundary; if the service is compromised or the PEP is bypassed, encryption at rest does not stop content reading. Key access, workload identity, DB/object permissions, and audits must be verified **simultaneously**.

Do not infer from the diagram that every backup always contains identical ciphertext/DEKs. Certain backup/restore workflows, SQL dumps, or exports write **plaintext** unless explicitly designed otherwise.

## 8. Choosing DEK Scope and Limiting Blast Radius

Sharing one DEK across many objects simplifies operations but widens the blast radius if the key is compromised. Conversely, per-object DEKs increase metadata, KMS operations, and operational overhead.

| Data Key Scope | Advantages | Trade-Offs/Risks |
| --- | --- | --- |
| **One key for a large dataset** | Minimal metadata, simple integration | Wide impact on compromise; hard to selectively erase via key. |
| **Per tenant** | Limits impact across organizations | Many objects in the same tenant still depend on one DEK/KEK scope. |
| **Per record/object** | Tighter isolation, supports per-object lifecycles | Many wrapped keys and management overhead. |
| **Per field/category** | Separate policies for contacts/documents/secrets | Complex queries, multiple decryption paths, and rotation. |
| **Per purpose/recipient** | Can restrict readability for specific tasks | Must handle multi-purpose cases and legitimate sharing. |

**Decisions depend on the threat model and retention/deletion needs.** Do not mandate a universal "standard" key count across all services. For multi-tenancy, tenant-specific DEKs/KEKs or encryption context can aid isolation, yet **tenant isolation must still be enforced at IAM, DB, API, and KMS**.

### KEK Is Not Always Used Directly to Encrypt Every Record

Never use a root KEK to AES-GCM every payload if envelope design specifies DEKs. A KEK is governed and rotated differently from DEKs; **KEK rotation** and **payload re-encryption with a new DEK** are separate operations.

## 9. Key Management: Origin, Permissions, Custody, and Accountability

**Key management** often decides whether encryption at rest truly protects data during a breach.

| Decision | Implementation Question |
| --- | --- |
| **Key generation** | Are keys created by CSPRNG/KMS at approved strength and algorithm? |
| **Key custody** | Does KMS/HSM or the app hold keys? Are plaintext keys in configs/secret stores/logs? |
| **Key owner** | Who governs key policies and approves changes? |
| **Key separation** | Who can encrypt, decrypt, rotate, schedule deletion, and restore? |
| **Access binding** | How are workload identity and tenant/purpose/resource bound? |
| **Key versioning** | During rotation, can old ciphertexts still be decrypted under the right version? |
| **Key region/location** | Where do backups and cross-region flows require keys? |
| **Availability** | If KMS is unavailable, does the system fail safe or rely on bounded caches? |
| **Auditing** | Are decrypt/unwrap requests logged with minimal metadata? |
| **Retention and destruction** | Which keys are kept for records or backups under obligation; when are they destroyed? |
| **Incident response** | On suspected key leak, how are identities isolated, scope investigated, and keys replaced? |

A service account reading storage while holding decrypt rights across many tenants becomes a **concentration of risk**. Scope service identities to tasks, isolate production/test environments, restrict key admin actions, and control special privileges.

### Separating KMS Permissions

- **Encrypt/wrap** does not require permission to decrypt all existing objects.
- **Decrypt/unwrap** requires checking purpose and resource scope per design.
- **Rotate key** does not inherently require permission to extract all raw data.
- **Disable/delete key** can render data unrecoverable, requiring approvals and hold/backup checks.
- **IAM/KMS admin** roles should be separated from regular users reading business data whenever feasible.

IAM, key policies, grants, and runtime configurations must be audited as part of data protection, not merely checking an `encrypted=true` flag in storage.

## 10. AEAD and Additional Authenticated Data (AAD)

For application-layer field/object encryption, **AAD** binds ciphertext to metadata without encrypting that metadata, detecting misplaced or tampered ciphertexts.

Example AAD contents:

~~~json
{
  "tenantRef": "tenant-8",
  "recordRef": "ticket-204",
  "fieldRef": "customerMessage",
  "cryptoFormatVersion": 2,
  "purposeScopeRef": "SUPPORT_CASE_RESOLUTION"
}
~~~

On decryption, the app must reconstruct the **exact authenticated AAD bytes** using a deterministic serialization rule. If key order or encoding varies without canonicalization, AAD comparison fails. AAD **is not kept confidential by encryption**; avoid putting unnecessary sensitive personal info in AAD just because it sits outside ciphertext.

### Ciphertext Swapping Risks

Suppose two tickets store separate contact fields. If the system fails to bind ciphertext to tenant/record/field, an attacker with DB write access lacking the key can swap ciphertexts; the app would validly decrypt strings into the wrong context. Proper AAD binding and authorization checks mitigate this risk.

**Do not rely on AAD in place of row-level authorization.** AAD detects cryptographic mismatches between ciphertext and verified context; it does not decide whether a user may view data.

### AES-GCM Nonces

AES-GCM requires **never reusing a key–nonce pair**. A common choice is a 96-bit nonce per implementation guidance, properly generated or managed via non-repeating counters under the same key. At high volume, design proper nonce/key-lifetime management; **random generation is not an absolute proof collisions cannot occur**.

Never write nonce functions from timestamps, recordIds, or standard `Random`. Never reuse a nonce when retrying encryption with the same DEK unless following a compliant mode design.

## 11. Versioned Ciphertext Formats and Minimal Metadata

Never store ciphertext as a mysterious blob lacking algorithm, key version, or authentication metadata. An envelope may look like:

~~~json
{
  "cryptoFormatVersion": 2,
  "algorithm": "AES-256-GCM",
  "keyRef": "kms-key-ref-7",
  "wrappedDek": "<base64-wrapped-dek>",
  "nonce": "<base64-nonce>",
  "ciphertextAndTag": "<base64-ciphertext-and-tag>",
  "aadSchemaRef": "SUPPORT_FIELD_AAD@2",
  "sourceClassificationRef": "CONFIDENTIAL",
  "recordRef": "ticket-204"
}
~~~

Values are illustrative, not a default API contract. **keyRef is a reference, not a plaintext key.** Storing wrapped DEK alongside ciphertext fits envelope encryption, provided key-grant bypasses are checked.

### Versioned Elements to Govern

- Crypto format and serialization version.
- Algorithm/mode and required parameters.
- Key reference/version and usage policies.
- AAD schema and canonicalization rules.
- Data label and handling policy version.
- Record/source revision, tenant, and approved purpose.
- Migration/rotation status tracking payloads needing further processing.

Format migrations must never dump plaintext to uncontrolled staging files, and rolling back old app binaries must not cause new ciphertexts to be decrypted under an incompatible mode.

## 12. Pseudocode for Boundary-Compliant Encryption and Decryption

~~~text
function encryptSensitiveField(actor, resource, fieldRef, plaintext):
    assertAuthorized(actor, "WRITE_FIELD", resource, fieldRef)
    classification = trustedLabels.resolve(resource, fieldRef)
    purpose = trustedWorkflow.resolveApprovedPurpose(actor, resource)
    assertProcessingAndStorageAllowed(classification, purpose)

    cryptoPolicy = approvedCryptoPolicy.forCategory(classification)
    dek = trustedCryptoService.generateDataKey(cryptoPolicy)
    aad = canonicalizeTrustedContext(
        resource.tenantRef, resource.reference, fieldRef,
        cryptoPolicy.formatVersion, purpose
    )
    nonce = generateNonceAccordingToApprovedAlgorithm(dek, cryptoPolicy)
    sealed = approvedAead.encrypt(dek.plaintext, nonce, aad, plaintext)
    wrappedDek = trustedKms.wrap(dek, cryptoPolicy.kekRef, aadPolicyContext)

    secureStorage.writeAtomically(
        resource.reference, fieldRef,
        ciphertext = sealed.ciphertextAndTag,
        nonce = nonce,
        wrappedDek = wrappedDek,
        keyRef = cryptoPolicy.kekRef,
        aadSchemaRef = cryptoPolicy.aadSchemaRef
    )
    bestEffortClearTemporarySecrets(dek, plaintext)
    auditMetadataOnly("FIELD_ENCRYPTED", resource.reference, fieldRef)


function readSensitiveField(actor, resourceRef, fieldRef, purposeRef):
    decision = trustedPolicyEngine.evaluateCurrent(
        actor, resourceRef, "READ_PLAINTEXT_FIELD", purposeRef
    )
    if decision != "PERMIT":
        deny()

    envelope = secureStorage.readCiphertext(resourceRef, fieldRef)
    assertEnvelopeFormatAndPolicySupported(envelope)
    assertNoRevokedOrExpiredDataUse(envelope, actor, purposeRef)
    aad = rebuildCanonicalAadFromTrustedMetadata(envelope, resourceRef, fieldRef)

    dek = trustedKms.unwrapWithScopedWorkloadIdentity(
        envelope.keyRef, envelope.wrappedDek, trustedKmsContext(envelope)
    )
    plaintext = approvedAead.decryptAndVerify(
        dek, envelope.nonce, aad, envelope.ciphertextAndTag
    )
    if authenticationTagInvalid:
        denyAndAlertWithoutPlaintext()

    return applyMandatoryProjectionMaskingOrAction(
        plaintext, decision.obligations
    )
~~~

**Important:** this is policy pseudocode; real implementations must handle transactions for partial ciphertext/key metadata writes, KMS errors, RAM bounds, best-effort zeroization, and authoritative AAD sources. If permission allows only MASKED_READ, **never use READ_PLAINTEXT_FIELD as a generic path while dropping obligations**; decrypt only inside the authorized zone and emit scoped output.

When decryption fails, **never skip authentication tags, fall back to broader keys, or log plaintext**. States must distinguish tampering/corruption, wrong key version, policy denial, and KMS unavailability for incident handling without leaking details to unauthorized callers.

## 13. Java AES-GCM Example at the Cryptographic Function Level

The Java snippet below illustrates **an API encrypting/decrypting a single payload** using an AES `SecretKey` supplied by the key management layer. It **does not** solve KMS, wrapped DEK storage, key rotation, authorization, large-scale nonce lifecycles, auditing, or retention. Use solely as a building block alongside approved crypto libraries/policies.

~~~java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmExample {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RNG = new SecureRandom();

    public record Sealed(byte[] nonce, byte[] ciphertextAndTag) {}

    public static Sealed encrypt(
            SecretKey dek, byte[] plaintext, byte[] aad
    ) throws GeneralSecurityException {
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, dek, new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        return new Sealed(nonce, ciphertextAndTag);
    }

    public static byte[] decrypt(
            SecretKey dek, Sealed sealed, byte[] aad
    ) throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE,
            dek,
            new GCMParameterSpec(TAG_BITS, sealed.nonce())
        );
        cipher.updateAAD(aad);
        return cipher.doFinal(sealed.ciphertextAndTag());
    }
}
~~~

### Important Limitations of the Example

1. **DEKs must come from the key management layer**, never hardcoded or embedded in source/repositories.
2. Random 96-bit nonces must be assessed against **encryption count under the same DEK** and collision tolerance; production needs a formal uniqueness strategy.
3. AAD must come from **authoritative metadata**, canonically serialized and scope-checked.
4. `Sealed` wraps mutable byte arrays; callers must prevent silent mutation and validate formats/lengths on untrusted inputs.
5. The Java runtime may keep copies of plaintext/DEKs in the heap or GC; zeroization is best-effort and does not guarantee clearing all memory copies.
6. Stop using plaintext once permissions expire; enforce authorization at the service/API.
7. Decryption with wrong keys/AAD/tags must fail; errors must never result in granting access.
8. Never use this snippet to roll a custom key management system or replace a vendor/KMS-supported SDK.

For unit verification, generate a test DEK containing no real secrets, use matching AAD across encrypt/decrypt, and tamper with one byte of ciphertext, tag, and AAD: the system must **never return plaintext** when integrity verification fails.

## 14. Database-Level Encryption and Transparent Data Encryption (TDE)

**TDE** encrypts datafiles and certain logs or backups at the database engine layer. It helps protect data stolen directly from storage media or snapshots without major SQL changes.

### What to Verify with a Specific Product

- Are datafiles, temporary tablespaces, redo/transaction logs, and replication files protected?
- Do native backups, logical dumps, CSV exports, and database snapshots share the same mechanism?
- Where do master keys/keystores reside, and who owns backup keys and unlock rights?
- On DB startup, how does the engine access the KEK, and how do SELECT-privileged users see plaintext?
- Do full-text indexes, materialized views, CDC connectors, and query result caches contain plaintext?
- Does rotation cause downtime or affect replicas/restores or migrations?
- Which boundaries can database administrators or service DBAs bypass?

**TDE does not replace row-level access control or field-level encryption** when the requirement is "DB operators must not see specific fields." Since the DB engine returns decrypted values on SELECT, query-layer permissions and logging still govern exposure.

### Difference Between Disk Encryption and TDE

Disk encryption encrypts volumes/blocks, whereas TDE encrypts within the DB engine or DB storage per product design. Both can protect against offline file theft, yet **they differ in key governance, backup integration, and live-instance behavior**. Never assert protection levels from feature names alone; inspect documentation and configuration for the actual DB/cloud version.

## 15. Field-Level Encryption and Ciphertext Storage Schemas

When restricting who can read contact numbers or document contents, encrypt at the application layer **before writing to the database**.

~~~sql
-- PostgreSQL: illustrative table storing only ciphertext envelopes and metadata.
-- Encryption/decryption happens inside an authorized crypto boundary.
CREATE TABLE protected_ticket_field (
    ticket_ref          text NOT NULL,
    tenant_ref          text NOT NULL,
    field_ref           text NOT NULL,
    crypto_format_ver   integer NOT NULL,
    key_ref             text NOT NULL,
    wrapped_dek         bytea NOT NULL,
    nonce               bytea NOT NULL,
    ciphertext_and_tag  bytea NOT NULL,
    aad_schema_ref      text NOT NULL,
    source_revision     bigint NOT NULL,
    PRIMARY KEY (ticket_ref, field_ref)
);
~~~

This schema reduces the ability of DB operators to read plaintext directly **provided they lack corresponding decrypt rights**. However:

- `ticket_ref`, `tenant_ref`, and `field_ref` can still act as identifying or linkable metadata.
- `wrapped_dek` alone cannot decrypt if the KEK is protected, yet key grants and crypto boundaries must stay genuinely separated.
- Indexing, full-text search, reporting, and JOINs on encrypted data can be restricted.
- An object with multiple copies/versions may hold different key envelopes; retention must cover all of them.
- SQL dump backups store this table as ciphertext, while other tables/columns may still contain plaintext.
- If the application decrypts and logs debug output or sends full entities to an AI vendor, field-level encryption benefits drop sharply.

**Avoid putting PII unnecessarily into auxiliary column names, logs, filenames, or object keys**; encrypting content does not protect metadata.

## 16. Object Storage: Server-Side and Client-Side Encryption

Object storage typically supports several ways to protect stored data:

| Option | Who Governs Keys? | Notes |
| --- | --- | --- |
| **SSE with service-managed keys** | Provider/storage service per product model | Easy to operate; key control and auditing depend on the service. |
| **SSE with customer-managed keys** | Organization governs part of key policy/lifecycle via KMS | Storage + KMS permissions, rotation, key regions, and backups need review. |
| **Client-side/application encryption** | App encrypts before uploading object | Provider may receive only ciphertext; org must govern wrapped DEKs and decrypt paths. |
| **Multi-layer combination** | Both client-side and storage encryption | Does not prove safety if plaintext sits in temp/logs or apps have broad permissions. |

### Bucket/Object Policies

A bucket using SSE **still must** restrict read/write/list, block public exposure per policy, and govern cross-account access, credentials, pre-signed URLs, object versions, and lifecycles. When using KMS, assess **key policies, grants, identities, encryption contexts**, and snapshot copy/create permissions.

### An Easily Missed Example

An app uploads a file to an encrypted bucket, downloads it, runs OCR, and saves plaintext results to logs or a separate staging bucket. Having `encrypted=true` on the source object **does not protect derived copies**. Data maps must include OCR text, thumbnails, cached previews, indexes, worker temp files, and backups.

## 17. Encryption at Rest, Data Classification, and Minimization

Encryption should be chosen by **data category, sensitivity, purpose, threat model, and recipient boundaries**, not a single system-wide flag.

| Data Group | Minimization Question | Encryption Considerations |
| --- | --- | --- |
| **Contact data** | Is storing plaintext really needed, or is a relay reference enough? | Encrypt source and authorized temp zones; tokenization/relays reduce decrypt locations. |
| **Identity document** | Must the full image remain stored after verification? | Strong file/object encryption; narrow decrypt rights; file and thumbnail retention. |
| **Support free text** | Might it contain unexpected sensitive data? | Storage + field/file protection; redaction/logging restrictions. |
| **Payment/transaction metadata** | Which fields are needed for operations/reconciliation? | Protect per applicable rules; never send raw to dashboards just for COUNT. |
| **Authentication secrets** | Can plaintext storage be avoided or moved to a secret vault? | Never use general encryption to justify storing passwords; password verification needs dedicated one-way hashing. |
| **Audit logs** | Are raw bodies needed, or metadata only? | Strip raw payloads; log storage encryption and separate access/retention. |
| **Aggregated metrics** | Are there small groups or individual inference risks? | Separate classification; appropriate at-rest protection even without direct IDs. |
| **Test datasets** | Can synthetic data be used? | Never clone production PII merely because test environments use encryption. |
| **Backups/snapshots** | Is keeping this copy necessary, and who may restore it? | Backup encryption with separated key/restore rights and clear lifecycles. |

**Encryption protects data that must be retained**, not an excuse to **collect or keep more**. If the purpose only requires weekly order counts, aggregate near the source rather than granting BI decryption keys for all customers.

## 18. Encryption vs. Masking, Hashing, Tokenization, and Anonymization

| Technique | Goal | Original Data Recoverable? | Key Caveats |
| --- | --- | --- | --- |
| **Encryption** | Hides content from those lacking keys | Yes, with keys/decrypt permissions | Plaintext exists during processing; key access is critical. |
| **Masking/redaction** | Limits content exposed to viewers/consumers | Design-dependent; source copy may remain | UI masking does not stop APIs from sending plaintext. |
| **Tokenization/pseudonymization** | Replaces values with reference tokens | Possible via vault/mapping, or irreversible per model | Stable tokens can link people across systems. |
| **Password hashing** | Verifies passwords without decrypting stored passwords | No, by one-way design | Requires dedicated password hashing with salts and suitable parameters. |
| **Cryptographic hash** | Fingerprint/integrity or derived ID in proper context | Not directly decrypted, yet guessable/lookup-prone for small domains | Hashing emails/phones does not auto-anonymize. |
| **Aggregation** | Reduces granularity to group figures | Does not return raw individual records in standard output | Small groups and differencing can still enable inference. |
| **Anonymization** | Eliminates identifiability under applicable criteria | Context- and risk-assessment-dependent | Key-reversible encryption is not inherently anonymous. |

Ciphertext can remain **protected personal data** if the organization or related parties have a valid decryption/linkage path. Never downgrade classification to PUBLIC or drop it from data maps simply because encryption is on.

## 19. Querying, Searching, and Analyzing Encrypted Fields

Field-level encryption typically eliminates standard database operations over plaintext:

- **Equality search:** direct plaintext matching fails when ciphertext is randomized.
- **Range queries and sorting:** ciphertext order does not reflect original values.
- **Full-text search:** indexes typically need plaintext or specially designed derivatives.
- **Aggregation:** SUM/AVG/COUNT(DISTINCT) over sensitive data no longer runs out of the box.
- **JOINs:** joining on encrypted attributes is hard without references or specialized models.

### Suitable Design Alternatives

1. **Avoid querying sensitive fields:** store ciphertext and process by non-sensitive identifiers where permitted.
2. **Task/relay APIs:** users invoke actions while systems decrypt within protected boundaries.
3. **Source projections or aggregates:** avoid decrypting entire datasets in BI or search.
4. **Derived indexes with dedicated policies:** if needed, evaluate linkability, dictionary attacks, encryption, and index retention.
5. **Specialized searchable designs:** consider specialized cryptographic techniques only when genuinely required, with threat models and leakage assessments; never claim encrypted search leaks nothing.

**Deterministic encryption** can leak equality and distributions, especially over small domains like region codes or statuses. Never pick deterministic encryption merely for "easy queries" while ignoring leakage; never use it on highly predictable data without thorough assessment.

### Avoid Bulk Decryption to Find One Record

Instead of pulling millions of ciphertexts into an app and decrypting each to filter by phone, revisit the search purpose, choose a different reference, use a narrowly scoped workflow, or adopt an approved indexing solution. Bulk decryption both wastes resources and widens the plaintext surface.

## 20. Overlooked Copies: WAL, Temp, Cache, Logs, and Indexes

Sensitive data can appear outside primary tables:

| Location | Threat | Controls |
| --- | --- | --- |
| **DB transaction logs/WAL** | May hold values or records modified by writes | Verify log encryption/backups per DB product. |
| **Temporary tables/sort spills** | Query engine writes intermediate data to disk | Protect storage, limit queries and plaintext staging. |
| **Application temp files** | OCR/conversion/upload writes plaintext files | Process in authorized zones, TTL, cleanup, and permissions. |
| **OS swap/crash dumps** | RAM contents may flush to disk | Hardening, dump controls, disk protection, and ops hygiene. |
| **Search indexes** | Snippets/text built from decrypted plaintext | Index encryption, query-time ACLs, delete propagation. |
| **Object thumbnails/previews** | Derivatives may show identity photos | Match category/classification and lifecycle reviews. |
| **Logs/traces/error trackers** | Payloads, exceptions, request headers holding PII/secrets | Avoid logging raw; structured metadata and source scrubbing. |
| **Queues/DLQs** | Queued messages holding raw fields | Minimal payloads, TTL, permissions, post-revoke retry checks. |
| **Browser/offline caches** | Frontend retains responses post-logout | Cache-control, device security, omit unneeded fields. |
| **BI exports/notebooks** | Users export decrypted ciphertexts to CSV | Export grants, data minimization, file/backup encryption, and expiry. |

Saying "the database has TDE" **does not prove these assets are protected**. Inventory each asset, data type, storage location, and access privilege. Where new plaintext paths exist, reduce their count and lifetime.

## 21. Backups, Snapshots, Replicas, and Disaster Recovery

Backups persist long-term and often hold special recovery privileges. **Primary database TDE does not guarantee a logical dump or CSV export is ciphertext.**

### Mandatory Backup Questions

1. Is the backup a **physical snapshot**, native backup, or logical dump? How is data encrypted in each?
2. Are backup encryption keys **different from or shared with** production keys? What permission boundaries does that create?
3. Who can **list, download, restore, decrypt**, and alter key policies?
4. Does restoring in another region/account/environment require additional grants?
5. Do backup objects have separate versioning, immutability, retention, and deletion conditions?
6. Across key rotations or revocations, which **key versions** do legacy snapshots use?
7. Could a deleted/corrected record **resurrect after a restore**?
8. Are actual restore tests run proving availability without exposing plaintext to wrong actors?

### Restores Must Reconcile Current Policy

~~~text
1. Restore snapshot into an isolated zone with exact permissions and key scope.
2. Validate backup integrity and key formats/versions.
3. Reconcile corrections/revocations/deletions since the snapshot timestamp.
4. Reapply current retention, legal holds, ACLs, and data labels.
5. Verify indexes/caches/derived copies are rebuilt with exact scope.
6. Permit production serving only after review and verification.
~~~

**Never arbitrarily delete backup keys to reduce retention** if records still have retention obligations, restore needs, or incident-response holds. Conversely, never keep all keys forever just because they were once used for backups; retention and destruction policies need clear owners and scopes.

## 22. Rotation: KEK Rewrapping Differs from Re-Encryption with a New DEK

**Key rotation** is not a single operation. At least three forms must be distinguished:

| Operation | What Changes? | Caveats/Notes |
| --- | --- | --- |
| **KEK rotation** | Key version wrapping new DEKs or KEK material changes | Legacy payloads may still need old KEK/versions to unwrap. |
| **DEK rewrapping** | Same DEK re-wrapped under a new KEK/version | Ciphertext payload unchanged; prior plaintext DEK exposure remains a risk. |
| **DEK rotation/re-encryption** | Payload re-encrypted with a new DEK/nonce | Resource-intensive; requires consistency, temp plaintext protection, and versioning. |
| **Access grant revocation** | Revokes a principal/workload's key access | Does not render previously exported plaintext unreadable. |
| **Key destruction** | Removes unwrap/decrypt capability within defined scope | Can cause permanent data loss; check holds/backups/alternate copies. |

### Rotating in Response to Key Exposure

If a DEK may be compromised, simply rewrapping that DEK **does not eliminate exposure from the old DEK**. Issuing a new DEK, re-encrypting payloads, revoking grants, inspecting ciphertexts/exports/backups, and assessing accessed data may all be required.

When rotating KEKs solely for governance schedules, whether full payload re-encryption is required depends on design; never assume it is always needed or never needed.

### Safe Migration

1. Inventory keys, data objects, wrapped DEKs, and authorized principals.
2. Define scope and approval policies.
3. Ensure new key versions/formats are supported with rollbacks that do not weaken security.
4. Rewrap/re-encrypt inside trusted zones without staging plaintext out of scope.
5. Verify decryption via valid paths, integrity tags, and post-migration policies.
6. Shift traffic with canaries/monitoring where appropriate.
7. Disable/destroy old keys only when no valid copies need them or proper disposal decisions are approved.

## 23. Retention and Crypto-Erasure: Critical Limitations

**Crypto-erasure (cryptographic erasure)** makes encrypted data undecryptable by **destroying irreplaceable key material** under the assumption that encryption boundaries and copies are properly governed. It can support disposition, yet **is not automatically equivalent to every data deletion requirement**.

### Conditions to Examine

- Which **keys/wrapped DEKs/backup keys** can decrypt the object's ciphertext?
- Are plaintext copies in DB dumps, logs, emails, partners, tests, RAM snapshots, or exports?
- Are DEKs cached, copied to other services, or backed up from key managers?
- Does one KEK protect multiple objects with **different retention schedules**?
- Are there legal holds or approved purposes still requiring partial data retention?
- Is key destruction confirmed everywhere required per KMS/HSM lifecycles?
- Must minimal metadata evidence remain post-disposition without retaining expired data?

### Risk Example of Destroying a Shared Key

~~~text
KEK-A protects DEKs for:
  ticket-1: eligible for deletion
  ticket-2: still under recordkeeping obligation
  ticket-3: under active valid legal hold

Destroying KEK-A to delete ticket-1:
  can render ticket-2 and ticket-3 unrecoverable.

Solutions must evaluate per-object DEK isolation
and related keys/versions, never blindly destroying shared keys.
~~~

Conversely, deleting one `wrappedDEK` inside an object does not prove **no wrappedDEK copies exist in backups** or plaintext exports. Disposition actions must follow **retention triggers, purposes, holds, classifications, and copy lineage**, not merely an `encrypted=true` flag.

### Do Not Confuse Revocation with Deletion

Revoking a principal from KMS blocks new decrypt requests; if that principal already downloaded plaintext or DEKs earlier, revocation **cannot erase already-acquired copies**. Incident response or deletion requests must account for external recipients and cached/backed-up copies.

## 24. Protecting Secrets, Passwords, and Tokens in Storage

Not all secret data requires the same encryption model.

| Data | Typically Suitable Approach | Notes |
| --- | --- | --- |
| **Login passwords** | Dedicated password hashing with salts and strong parameters | Never store decryptable passwords like routine business data. |
| **Reusable API keys/credentials** | Secret manager/vault, encryption, and narrow service access | Rotation, expiry, auditing, and log prevention. |
| **Short-lived tokens** | Store hashes/metadata or state alone where sufficient | Do not keep plaintext tokens past expiry; prevent replay. |
| **Encryption keys** | KMS/HSM under key policies | Never hardcode in app.yml, source code, or container images. |
| **Conditionally used contact phones** | Field encryption + contact relays/tokenization | Limit how many services see original values. |
| **Historical audit business data** | Appropriate encryption + versioning + retention | Never delete indiscriminately when valid obligations exist. |

**Do not store AES keys as plaintext environment variables and assume absolute safety.** Environment variables/secret mounts can deliver secrets in some architectures, yet require checking process permissions, crash dumps, debug/admin tools, secret rotation, and exposure risk. For sensitive data, prefer dedicated key management per approved design.

## 25. Multi-Tenant and Third Parties: Key Boundaries Must Match Data Boundaries

In multi-tenant or partner-sharing systems, a critical flaw is **overly broad decrypt grants**.

### Pre-Decryption Verification Conditions

| Condition | Example |
| --- | --- |
| **Principal identity** | Authenticated service, active account, and approved workload. |
| **Tenant binding** | Resource tenant matches principal scope. |
| **Purpose** | DELIVERY_CONTACT, SUPPORT_RESOLUTION—not unapproved reuse. |
| **Resource/action** | Which fields allowed, read or relay-only, is export allowed? |
| **Sensitivity/category** | Current label and corresponding handling policy. |
| **Recipient** | Allowed to send to specific vendor; does output follow need-to-know? |
| **Time and context** | Assignment active; token/grant unexpired. |
| **Lifecycle** | Record not restricted/disposed under an active decision. |

A KMS key policy **cannot always verify every business rule** like ticket assignments or purposes. Combine application PEPs/PDPs, key grants/cryptographic contexts, and anti-bypass safeguards. Never assume KMS knows which ticket a decrypt call serves unless the app proves/binds it.

### Third-Party Data Sharing

If a partner only needs to send notifications, a **contact relay API** can beat handing over ciphertext plus decrypt permissions. If a partner must process images, evaluate exact fields needed, decryption locations, subprocessors, and their retention. Sending ciphertext while also supplying keys to a partner **still shares readable data** and cannot be claimed to block out-of-purpose use.

### Customer-Managed Keys

Letting customers govern part of key policy adds control, yet must clarify who can disable, restore, rotate, export, and hold plaintext copies. If a key admin loses keys, data may be unrecoverable; architectures need approval workflows and recovery support matching agreements.

## 26. Availability, Performance, and Operational Costs

Encryption at rest introduces trade-offs requiring upfront planning:

| Factor | Issue | Controls to Consider |
| --- | --- | --- |
| **KMS latency** | Per-object/request unwrapping adds latency and cost | Scoped/short-TTL DEK caching, bounded batching, without widening rights. |
| **KMS outage** | App cannot decrypt | Safe fallbacks, alerts, DR plans, and risk testing. |
| **Ciphertext expansion** | Nonces, tags, wrapped DEKs increase storage | Capacity planning and versioned metadata. |
| **CPU** | Encryption/decryption consumes compute | Use optimized libraries; benchmark on realistic workloads. |
| **Search/indexing** | Field encryption limits queries | Adjust data models and use cases; avoid bulk decryption. |
| **Key rotation** | Re-encrypting many objects generates load | Batched migrations, canaries, checkpoints/idempotency. |
| **Data corruption** | Tag mismatches fail decryption | Incident handling, redundancy, and valid restores. |
| **Key loss** | Permanent data loss possible | Key lifecycles and role-separated DR plans. |
| **Snapshot copies** | Multiple object versions use legacy keys | Inventories and retention/key-version mappings. |

**Never place plaintext DEKs in long-lived caches just to cut latency.** If DEK caching is unavoidable, enforce strict scope, TTL, process permissions, revocation handling, and memory-exposure risk modeling. Never use KMS outages as an excuse to revert from encryption to uncontrolled plaintext storage.

## 27. Policy-as-Data for Encryption at Rest

The YAML below is a **logical review sample**, not native configuration for any cloud KMS, database, or encryption library. `APPROVED` values and `keyRef` entries must be verified against governance and live environments.

~~~yaml
encryptionAtRestPolicy:
  policyId: SENSITIVE_RECORD_AT_REST
  version: "3.0"
  ownerRole: data_security
  dataOwnerRole: support_data_owner
  approvalStatus: APPROVED
  labelVocabularyRef: DATA_LABELS@2.0
  purposeRegistryRef: TRUSTED_PURPOSE_REGISTRY

  protectedAssets:
    - assetRef: support-ticket-attachments
      classificationRef: RESTRICTED
      purposeRef: SUPPORT_CASE_RESOLUTION
      storageRef: approved-document-store
      encryptionLayers:
        - STORAGE_ENCRYPTION
        - APPLICATION_OBJECT_AEAD
      dekScopeRef: DOCUMENT_OBJECT_SCOPE
      kekRef: KMS_SUPPORT_DOCUMENTS
      cryptoFormatRef: SUPPORT_OBJECT_CIPHER@2
      aadSchemaRef: DOCUMENT_SCOPE_AAD@2
      copyLineageRef: SUPPORT_ATTACHMENT_DERIVED_COPIES
      retentionPolicyRef: SUPPORT_ATTACHMENT_RETENTION

    - assetRef: support-contact-field
      classificationRef: CONFIDENTIAL
      purposeRef: SUPPORT_CONTACT
      storageRef: support-database
      encryptionLayers:
        - DATABASE_STORAGE_ENCRYPTION
        - APPLICATION_FIELD_AEAD
      dekScopeRef: CONTACT_PER_RECORD_SCOPE
      kekRef: KMS_SUPPORT_CONTACT
      cryptoFormatRef: CONTACT_FIELD_CIPHER@2
      aadSchemaRef: CONTACT_FIELD_AAD@2
      copyLineageRef: SUPPORT_CONTACT_COPIES
      retentionPolicyRef: SUPPORT_CONTACT_RETENTION

  keyControls:
    keyAdministrationRoleRef: CRYPTO_KEY_ADMIN
    encryptWorkloadPolicyRef: APPROVED_WRITER
    decryptWorkloadPolicyRef: SCOPED_AUTHORIZED_READER
    requireIndependentKeyAccessAudit: true
    noPlaintextKeyInAppConfig: true
    rotateAccordingToApprovedKeyLifecycle: true
    destroyOnlyAfterRetentionAndHoldReview: true

  runtimeControls:
    defaultUnknownAction: DENY_AND_REVIEW
    enforceAuthorizationBeforeDecrypt: true
    failOnAeadTagMismatch: true
    rejectUnsupportedCryptoFormat: true
    prohibitRawPayloadLogging: true
    prohibitPlaintextTemporaryExport: true
    requiredFieldProjectionRef: APPROVED_SENSITIVE_FIELD_VIEW

  lifecycle:
    backupEncryptionPolicyRef: BACKUP_KEY_SEPARATION
    restoreReconciliationRef: RESTORE_POLICY_REAPPLY
    keyVersionInventoryRef: KEY_CIPHERTEXT_DEPENDENCY_MAP
    deletionAndHoldPolicyRef: APPROVED_DATA_DISPOSITION
    verificationRef: ENCRYPTION_AT_REST_CONTROLS

  reapprovalTriggers:
    - new_data_category_or_sensitive_field
    - new_storage_copy_or_region
    - new_decrypting_service_or_recipient
    - kek_or_dek_scope_change
    - crypto_algorithm_or_format_change
    - export_and_backup_change
    - key_incident_or_rotation_failure
    - retention_or_legal_hold_change
~~~

**Policy-as-data does not replace enforcement.** If YAML specifies `APPLICATION_OBJECT_AEAD` while the adapter still uploads plaintext, the control has failed. Test actual object formats and KMS/PEP permissions, not just config files.

## 28. Auditing and Observability Without Exposing Plaintext

Audits should prove sensitive operations occurred under proper authority:

~~~json
{
  "event": "protected_object_decrypt_attempt",
  "principalRef": "support-service-workload",
  "assetRef": "ticket-attachment-ref",
  "tenantRef": "tenant-8",
  "action": "READ_APPROVED_ATTACHMENT",
  "purposeRef": "SUPPORT_CASE_RESOLUTION",
  "policyRef": "SENSITIVE_RECORD_AT_REST@3.0",
  "keyRef": "KMS_SUPPORT_DOCUMENTS",
  "cryptoFormatRef": "SUPPORT_OBJECT_CIPHER@2",
  "decision": "DENY",
  "reasonCode": "MISSING_RESOURCE_ASSIGNMENT",
  "correlationRef": "req-opaque-15"
}
~~~

Never record plaintext, DEKs, KEKs, full AAD containing personal data, or raw documents in audits. **Metadata like `tenantRef`, `assetRef`, and `purposeRef` can still link to individuals or reveal activity**, requiring appropriate classification, access control, and retention.

### Key Metrics

| Metric | What It Reflects |
| --- | --- |
| **Encryption coverage** | Ratio of assets/storage/object versions encrypted per policy. |
| **Unencrypted copy findings** | Count of temp files/logs/exports/backups holding out-of-scope plaintext. |
| **Key policy exceptions** | Overly broad decrypt grants or key administration rights. |
| **Unusual decrypt volume** | Spikes in unwrap/decrypt counts by service/purpose. |
| **Decrypt denied by purpose/tenant** | Out-of-scope attempts blocked. |
| **AEAD tag failure rate** | Integrity/corruption errors needing investigation. |
| **Unsupported crypto format count** | Clients/workers unable to parse stored versions. |
| **Key rotation backlog** | Ciphertexts still dependent on keys/versions pending migration. |
| **Old key dependencies** | Stored copies/backups needing legacy keys, rationale, and retention. |
| **KMS availability/error rate** | Key errors affecting operations and safe fallbacks. |
| **Restore verification coverage** | Ratio of backups with authorized decrypt/restore tests. |
| **Deletion/crypto-erasure evidence** | Ratio of scopes disposed and verified; exceptions needing review. |
| **Field plaintext exposure** | Count of services/actors actually authorized to view original values. |

**100% encryption coverage does not mean 100% minimization.** A dataset can have every copy encrypted yet still be over-collected, kept past expiry, or decryptable by too many services.

## 29. Encryption at Rest Test Suite

| Scenario | Expected Outcome |
| --- | --- |
| Direct reading of datafiles/objects without keys | No plaintext recoverable from valid ciphertext. |
| Logical backup dump generated | Does not output raw sensitive data lacking approved safeguards. |
| DB user has SELECT without app-level key grant | Cannot read plaintext of fields protected by the architecture. |
| Different tenant service uses ciphertext and keyRef | Cannot decrypt across tenants; IAM/PEP/AAD scope enforced. |
| Attaching record A's ciphertext to record B | AEAD/AAD or other rules detect and block mismatched context use. |
| Single byte of ciphertext or authentication tag modified | Decryption fails; returns no data. |
| Mismatched AAD/schema version | Never skips tag checks or falls back insecurely. |
| Encrypting same plaintext twice under randomized AEAD | Ciphertexts do not match by default; nonce rules followed. |
| Nonce lifecycle/large-scale encryption | No key–nonce pair reuse; tested and monitored per design. |
| KMS grant revoked | New decrypt requests cannot use old rights out of policy; cache scopes reviewed. |
| KMS unavailable | Never stores plaintext or grants uncontrolled access. |
| Policy/label upgrades sensitivity | Legacy decrypt paths do not auto-loosen access. |
| Only READ_MASKED permission | Response contains no plaintext even if storage can decrypt. |
| CSV/report export | Authorized data only; encrypted export file and TTL/recipient per policy. |
| OCR and thumbnails | Derived copies encrypted/restricted with dedicated lifecycles. |
| Queue/DLQ holding PII-related messages | Minimal payload, retention, and storage protection verified. |
| Debug logs/error trackers | Free of DEKs, raw PII, ciphertext keys, or sensitive exception details. |
| KEK rotation | Old/new wrapped DEKs decrypt per policy without accidental data loss. |
| DEK re-encryption | No plaintext exposed in staging; object versions and key mappings reconciled. |
| Deleting a record while another legal hold applies | Never destroys shared keys needed by retained records. |
| Crypto-erasure proposed | Alternate keys/copies/plaintext and obligations inventoried; no overclaiming. |
| Restoring an old snapshot | Keys valid; corrections/ACLs/retention/deletions reapplied before serving. |
| Dev/test environment | Never reuses production keys or dumps real data; synthetic preferred. |
| Third party holds ciphertext without keys | Cannot read via unauthorized decrypt paths; metadata and sharing controlled. |

### Testing Without Real Personal Data

Use synthetic tickets, fake phone numbers, and non-sensitive test files. Grant test services isolated test keys; test flipping bytes, missing AAD, wrong tenants, and missing keys. **Never move production DEKs or secrets to test** just to prove AES runs.

## 30. Case Study: Protecting Tickets, OCR Files, and Backups

A retail platform operates:

~~~text
support-service:
  ticketRef, accountRef, contactPhone, customerMessage,
  attachmentRefs, issueType, dataLabel

document-service:
  stores uploaded PDF/image, preview, thumbnail and OCR text

support-database:
  disk encryption enabled; privileged SQL users can SELECT raw fields

object-storage:
  server-side encryption enabled for original PDFs
  shared staging bucket stores plaintext OCR exports temporarily

analytics:
  nightly raw ticket CSV export to a BI vendor

ai-provider:
  receives full support ticket and attachment for summarization

backups:
  native encrypted snapshot plus weekly SQL logical dump
  restore team has broad shared KMS decrypt grant

key-management:
  one broad key shared by documents from multiple tenants
  application environment contains a long-lived decrypt credential

operational-issues:
  debug logging includes request body and OCR text
  retention trigger for completed tickets was defined
  old OCR previews, exports and test dataset remain after closure
~~~

The dev team asserts the system already has **encryption at rest** because the database and object storage both have encryption enabled. The data owner wants to verify actual data protection and shrink plaintext/key scope rather than adding another padlock icon to a dashboard.

### Tasks

1. Define the **threat model** for disk snapshots, DB operators, app compromise, vendors, backups, and KMS admins.
2. Diagram **everywhere plaintext can exist**: DB queries, OCR, previews, CSVs, AI requests, logs, backups, and tests.
3. Choose **encryption layers** for database fields, document objects, staging, snapshots, and logical dumps; explain each layer's limits.
4. Design **DEK/KEK envelopes** and key access by tenant/purpose, clarifying who may unwrap.
5. Define **AAD binding**, crypto format, versioning, and rotation/restore lifecycles for attachments.
6. Propose replacing **raw BI exports** with aggregates and plaintext contacts with relays where sufficient.
7. Design **key rotation and key-exposure response** without mistakenly assuming DEK rewrapping alone suffices.
8. Evaluate **crypto-erasure** alongside retention triggers, legal holds, copies, backups, and released exports.
9. Provide a **test matrix, metrics, and evidence** proving reduced risk and fewer excess data copies.

### Reference Solution Guidance

**Task 1 – Threat model.** Disk/storage encryption defends against offline media theft; for SQL operators with plaintext SELECT, TDE does not protect the DB-operator boundary. If the app is compromised with broad KMS decrypt grants, data is still readable via valid paths. Separate key administration from decryption roles rather than treating encryption as a firewall.

**Task 2 – Data map.** List original PDFs, OCR text, previews, temp files, indexes, databases, CSVs, logs, traces, AI providers, snapshots, weekly logical dumps, and tests. Each copy requires an owner, purpose, sensitivity, protection, access, retention, and deletion path.

**Task 3 – Layers.** Keep volume/TDE and object storage encryption while eliminating unneeded plaintext staging; consider app-level field encryption for fields DB operators must not read; protect dumps per policy or avoid generating excess raw dumps. For AI/BI, do not send full records just because storage is encrypted.

**Task 4 – Keys.** Use DEKs scoped by approved object/tenant, wrapped under KMS KEKs, with grants tied to workload/purpose and separated environments. Remove long-lived decrypt credentials from shared configs; audit key access and measure blast radius.

**Task 5 – AAD and versioning.** Bind ciphertexts to tenant, ticketRef, field/objectRef, and format version via canonicalized AAD. Use approved AEAD; never reuse nonces under the same key. Store keyRef/wrappedDEK and migration state for safe restores/rotation.

**Task 6 – Minimization.** BI receives approved weekly aggregates by issueType with small-group checks; support sees masked fields where enough; notifications use relays instead of raw numbers. The AI vendor receives evaluated minimal docs/excerpts with no out-of-purpose reuse.

**Task 7 – Rotation/incident.** Revoke grants, identify potentially exposed key material, and re-encrypt with new DEKs where needed; never treat KEK rewrapping as fixing plaintext DEK leaks. Check snapshot/key dependencies and exported data.

**Task 8 – Lifecycle.** Reconcile retention triggers and holds before disposition. Inventory alternate DEKs/keys, cached plaintext, backups, partners, and temp artifacts before claiming scope-complete crypto-erasure. Never destroy shared KEKs losing objects that must be retained.

**Task 9 – Evidence.** Test cross-tenant access, DB SELECT vs. app field ciphertext, KMS denials, tag/AAD tampering, raw export scanning, staging cleanup, restore policy reapplication, crypto format versioning, and key migration. Track encrypted asset coverage while prioritizing **plaintext exposure, unencrypted copies, and services holding decrypt grants**.

## 31. Common Mistakes

| Mistake | Why Insufficient or Dangerous | Improvement Direction |
| --- | --- | --- |
| Database has TDE so nobody can read data | DB engine still returns plaintext to SELECT-privileged users/services | Access controls and field encryption if separate boundaries needed. |
| Encrypted data equals anonymous | Can be decrypted with keys and linked via metadata | Do not downgrade labels or omit from data inventory. |
| Encryption justifies collecting/keeping extra data | Encryption does not make excess data necessary | Independent data minimization and retention. |
| Sharing one key across all tenants and purposes | Key compromise causes broad impact | Design key hierarchy/scoping and IAM. |
| Storing keys alongside ciphertext under same rights | Attackers can grab both together | KMS/HSM with genuinely separated rights and identities. |
| Using a password or hardcoded string as an AES key | Lacks lifecycle, strength, and safe rotation | KMS-generated keys, CSPRNG, and vaults. |
| Reusing key–nonce pairs in AES-GCM | Can break mode security | Engineered and verified nonce strategies. |
| Skipping tag checks on decrypt errors | Loses integrity/anti-tamper guarantees | Mandatory AEAD tag verification. |
| Using AES-XTS as authenticated file encryption | XTS provides no AEAD integrity | Pick modes/designs matching the layer. |
| Putting PII in AAD assuming it is encrypted | AAD is authenticated, not hidden | Minimal, canonicalized AAD metadata. |
| Encrypting only original files | OCR previews, temp files, indexes, dumps/logs remain plaintext | Inventory and protect all derived copies. |
| Enabling SSE stops partners from reading objects | GET + KMS decrypt can return plaintext | Recipient/field/purpose scopes and grants. |
| READ permission implies DETOKENIZE/EXPORT | Actions carry distinct risk surfaces | Action-specific authorization. |
| Encrypting data yet logging raw for debugging | Logs create new sensitive copies | Metadata audits, redaction at source. |
| Enabling deterministic encryption everywhere for search | Leaks equality/frequency and linkability | Dedicated threat modeling and query design. |
| Rewrapping DEKs finishes key compromise response | Exposed old DEK still decrypts payloads | Re-encrypt if needed, investigate scope. |
| Deleting wrapped DEK equals deleting all data | Backups/keys/plaintext/exports may persist | Copy lineage, key dependencies, and verification. |
| Destroying a shared KEK to delete one record | Can lose other records under obligations or holds | Smaller key scopes and approvals. |
| Immediate key rotation is always safe | Can lose restorability or cause outages | Dependency inventory, migration, and testing. |
| Falling back to plaintext when KMS is unavailable | Introduces new exposures | Safe failures, alerts, and approved DR. |
| Encrypted backups need no restore review | Can restore old permissions and deleted records | Restore reconciliation and policy reapplication. |
| Encryption equals ransomware protection | Privileged processes can still corrupt/wipe data | Immutable backups, least privilege, and incident response. |
| AES is fast so decrypt whole tables to query | Expands plaintext exposure and overhead | Change query models/aggregates or task APIs. |
| Testing with production keys and dumps | Creates dangerous copies of secrets | Synthetic data, test keys, separate env rights. |

## 32. Self-Assessment Checklist

- Can I accurately define **encryption at rest** and distinguish it from in transit and in use?
- Can I explain the **threat model** and attacks that storage encryption does not block by itself?
- Do I know the differences among **full-disk, file-level, DB TDE, SSE, app field encryption, and client-side encryption**?
- Can I distinguish **confidentiality from integrity** and why **AEAD** is used for application payloads where suitable?
- Do I understand why **AES-GCM nonces must never repeat under the same key** and why XTS is not AEAD?
- Can I design **DEKs, KEKs, envelope encryption, and key references**?
- Is it clearly defined who may **encrypt, decrypt, unwrap, rotate, disable, and destroy**?
- Are **workload identities, tenants, purposes, and key scopes** separated to reduce blast radius?
- Do I know that **AAD authenticates context without hiding AAD contents**, and requires canonicalization?
- Does ciphertext include **format/key versions, nonces/tags, and policy metadata** sufficient for lifecycle governance?
- Is **authorization enforced at the point of decryption**, never treating KMS callability as rights to read every record?
- When only masked views or action APIs are needed, does the system avoid returning plaintext to callers?
- Have I inventoried **WAL/temp/swap, OCR/thumbnails/indexes, queues/DLQs, logs, and caches**?
- Do backups, snapshots, replicas, and logical dumps have dedicated **threat models and key/restore policies**?
- Can third parties receive ciphertext alongside decrypt capability, and is that scope approved?
- For BI/reporting, do I prioritize **source aggregation** over raw exports?
- Can I distinguish **KEK rotation, DEK rewrap, DEK re-encryption, grant revocation, and key destruction**?
- Upon suspected key compromise, do I avoid treating **rewrapping the same DEK** as resolving every scenario?
- Does crypto-erasure assess **alternate keys, plaintext copies, backups, legal holds, and retention**?
- When data reaches expiry, are **eligibility evaluation and copy reconciliation** executed before claiming deletion?
- On restore, are **corrections/deletions, ACLs, policies, and current key restrictions** reapplied?
- Are tests covering **tampered tags/AAD, cross-tenant access, key denials, rotation, restores, and decrypt grant drift**?
- Do audits log **outcomes, policyRefs, keyRefs, and reasonCodes** without storing plaintext/keys?
- Do metrics monitor **unencrypted copies, actors/services holding decrypt rights, and key dependencies**, not just `encrypted=true`?
- Do dev/test environments use **synthetic datasets and separate keys**, avoiding production dumps or secrets?
- Can I demonstrate that **encryption, authorization, minimization, and retention** coordinate around the same data map?

**Expected learning outcome:** learners can assess the real boundaries of encryption at rest, choose encryption levels suited to data categories, sensitivity, and threat models, design envelope encryption with DEK/KEK and KMS/HSM, safeguard nonces/AAD/key lifecycles, enforce decryption rights by tenant/purpose/action, govern source data and copies across databases, object storage, logs, backups, exports, and tests, and execute rotation, restores, retention, and crypto-erasure with evidence—without mistaking encryption for minimization, masking, authorization, or properly scoped deletion.
