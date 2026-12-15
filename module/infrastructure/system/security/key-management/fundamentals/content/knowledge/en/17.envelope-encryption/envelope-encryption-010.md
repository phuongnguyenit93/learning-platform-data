# Re-encrypting Data When Rotating DEK — Re-encrypting Data When Replacing the Data Key

## 1. What Is Re-encrypting Data When Rotating a DEK?

**Re-encrypting data when rotating a DEK** is the process of **decrypting data currently protected by an old DEK, verifying its integrity, and then re-encrypting it with a new DEK** using the appropriate algorithm, nonce/IV, and authenticated context. The system then stores **the new ciphertext together with the new DEK metadata**, while managing dependencies of old ciphertexts, backups, and old key versions.

A **DEK (Data Encryption Key)** is the key that directly protects content, typically using a symmetric cipher such as **AES-GCM**. In **envelope encryption**, the DEK is usually wrapped by a **KEK (Key Encryption Key)** in KMS/HSM. Therefore:

- **Rotating the KEK and re-wrapping the DEK** can leave the DEK and data ciphertext unchanged.
- **Rotating the DEK and re-encrypting data** replaces **the key that directly encrypts plaintext**, so new ciphertexts must generally be created if historical data is to be moved onto the new key.

For example, invoice `invoice-0123` currently uses `DEK-v1`:

~~~text
ciphertext_v1 = AES-GCM-Encrypt(DEK-v1, plaintext, nonce_v1, AAD_v1)
wrappedDEK_v1 = KMS-Wrap(KEK-v3, DEK-v1)

After rotating DEK and re-encrypting:
plaintext     = AES-GCM-Decrypt-Verify(DEK-v1, ciphertext_v1, nonce_v1, AAD_v1)
ciphertext_v2 = AES-GCM-Encrypt(DEK-v2, plaintext, nonce_v2, AAD_v2)
wrappedDEK_v2 = KMS-Wrap(chosen-KEK, DEK-v2)
~~~

**`DEK-v2` must be new key material** generated or derived according to an approved cryptographic design; you cannot merely change the `keyVersion` field from `v1` to `v2`.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this topic connects to the key lifecycle from **generation, provisioning, storage, usage, rotation, revocation, to destruction**, as well as **KMS/HSM, symmetric algorithms, access control, auditing, and data recovery**.

> **Principle:** Successful re-encryption must ensure **plaintext is preserved at the business level**, **new ciphertext and metadata are consistent**, **nonces are never reused against rules**, **data is not overwritten under concurrent writers**, and **the old DEK is not destroyed while dependent ciphertexts or backups remain**.

### Learning Objectives

1. Accurately distinguish **DEK rotation**, **KEK rotation**, **rewrap**, and **re-encrypt**.
2. Understand why you must **verify the authentication tag before accepting data** and re-encrypting it.
3. Design an envelope format containing **key ID/version, nonce, tag, AAD context, and revision**.
4. Build an online workflow with **dual-read/single-write, optimistic concurrency, batching, and retries**.
5. Choose among **new-write-only, lazy migration, bulk migration, or emergency re-encryption** strategies.
6. Use Java JCA/JCE to demonstrate the decrypt → encrypt flow with two separate DEKs.
7. Handle **backup/DR, KMS/HSM, IAM, caching, key compromise, rollback, and audit**.

## 2. Distinguishing DEK Rotation from KEK Rotation

This is the single most important distinction in envelope encryption.

| Property | **Rotate KEK / rewrap** | **Rotate DEK / re-encrypt** |
| --- | --- | --- |
| Key that changes | KEK protecting one or more DEKs | DEK directly protecting data |
| Does the DEK change? | **Usually no** when only re-wrapping | **Yes** |
| Does data ciphertext change? | **Usually no**, if DEK does not change | **Yes** when re-encrypting |
| Does wrapped DEK change? | Yes if moving to a new KEK | Likely yes because it wraps a **new DEK** |
| Need access to plaintext data? | Typically no, if a suitable rewrap API exists | **Yes** inside a secure processing boundary, unless a proven special mechanism exists |
| I/O load | Usually on wrapped keys/metadata | May have to read/write all data |
| Impact on nonce/tag | No need to regenerate data ciphertext | Must generate new nonce/tag per AEAD |
| When DEK is compromised | **Insufficient** to restore confidentiality | Must evaluate replacing DEK and re-encrypting |
| When KEK is compromised | Rewrap may be one step, but affected DEKs must be assessed | May be needed if the DEK was also compromised |
| Post-migration dependencies | Wrapped DEK and KEK version | Data, DEK version, backups, and old ciphertexts |

**Rewrap is not a synonym for re-encrypt.** In the standard model, rewrap only replaces the key protection layer; re-encrypt replaces the data encryption layer.

### A Small Example

~~~text
Before:
  DATA = E(DEK-A, invoice)
  WRAP = W(KEK-1, DEK-A)

Rotate KEK only:
  DATA = E(DEK-A, invoice)    # Unchanged
  WRAP = W(KEK-2, DEK-A)      # Changed

Rotate DEK and re-encrypt:
  DATA = E(DEK-B, invoice)    # Changed
  WRAP = W(KEK-2, DEK-B)      # Changed for the new DEK
~~~

**Conclusion:** Know which key directly encrypts data before writing rotation policies or migration jobs.

## 3. When Do You Truly Need to Re-encrypt Data?

Not every scheduled rotation requires re-encrypting all historical data immediately. Policy should distinguish between **stopping use of the old DEK for new data** and **migrating existing data**.

### 3.1. Scheduled Rotation

When a DEK reaches the end of its cryptoperiod, the organization can choose to:

- Use the new DEK for **new writes**, keeping the old DEK in decrypt-only mode per retention.
- Re-encrypt each record lazily when it is read/updated.
- Re-encrypt everything before an approved deadline.

Which option to choose depends on **risk tier, data classification, ciphertext volume, retention period, and operational capacity**.

### 3.2. Suspected or Confirmed DEK Compromise

If an adversary obtains the **raw DEK**, every ciphertext protected by that DEK that could have fallen into the adversary's hands must be evaluated. Replacing the DEK for new data and re-encrypting managed data should be considered urgently.

**However, re-encrypting today does not erase old ciphertexts, old DEKs, or plaintext that the adversary already copied earlier.** You must investigate history, backups, logs, caches, external copies, and corresponding incident obligations.

### 3.3. Changing Algorithms or Fixing Protocol Flaws

For instance, if the system previously used an unauthenticated mode or risked reusing AES-GCM nonces. Migration may require **replacing the DEK, ciphertext format, AAD, and validating source data**, not simply "encrypting again".

If old ciphertexts lack an authentication tag or have untrusted integrity, **you cannot claim the old data has been verified** merely by a successful decrypt operation. A dedicated source evaluation and integrity-handling process is required.

### 3.4. Changing Tenant or Organizational Boundaries

When separating tenants, production/staging environments, or data regions, an organization may want each tenant to have a **separate DEK** to limit blast radius. Data migration must guarantee **correct tenant scoping** and avoid using another object's AAD/key by mistake.

### 3.5. Changing KMS/HSM Providers

During a provider migration, if only the KEK changes and the DEK stays, you can rewrap; if new policy requires **DEKs to be generated and managed separately**, re-encryption may be mandatory. Never assume providers allow exporting or transferring raw key material between two providers.

## 4. Threat Model: What Does Re-encrypt Solve?

Before running a large job, determine **which material was or may have been compromised**.

| Exposed or Changed Item | Is Re-encrypt Mandatory? | Analysis |
| --- | --- | --- |
| KEK due for scheduled rotation, DEK still secret | Not necessarily | Rewrap may satisfy the objective |
| Plaintext DEK exposed | Usually must consider **replacing DEK + re-encrypting** | Old raw DEK still decrypts old ciphertexts |
| App credential with `Unwrap` permission stolen | Depends on evidence | Check which DEKs were returned and which ciphertexts were accessed |
| Private signing key compromised | Not the primary fix | Replace signing key, evaluate signatures/trust; unrelated to DEK by itself |
| AES-GCM nonce repeated under the same DEK | Requires scoped response/migration | Security risk increases even if raw DEK was not exposed |
| Certificate or public key expired | Not directly related | Replace cert/trust under PKI |
| Policy change separating keys per tenant | Depends on goal | May require re-encryption to isolate legacy data |
| Fixing `keyVersion` metadata without changing DEK | Not sufficient to call rotation | Must verify real key material and data |

### Core Risk Questions

**What has the adversary obtained?** If they possess `DEK-v1` and `ciphertext_v1`, generating `ciphertext_v2` cannot recover the confidentiality of plaintext already exposed. If the adversary only knows the key ID/metadata, the impact is entirely different from raw DEK exposure.

**Where does the shared secret lie?** If both DEK v1 and v2 are derived from a compromised master secret, changing only the derivation label may not restore confidentiality. You must replace the **trust root/master** and evaluate all descendant keys.

## 5. Envelope Encryption and DEK Scope

A typical architecture:

~~~mermaid
flowchart TD
    P[Original data] --> E[AES-GCM Encrypt with DEK]
    DEK[DEK generated via CSPRNG] --> E
    E --> C[(Ciphertext + nonce + tag + AAD context)]
    DEK --> W[Wrap / Encrypt DEK]
    KEK[KEK in KMS/HSM] --> W
    W --> WD[(Wrapped DEK + KEK ID/version)]
    C --> DB[(Object/DB record)]
    WD --> DB
    KM[Key inventory and rotation policy] --> DEK
    KM --> KEK
~~~

### How DEKs Are Scoped

| Scope of One DEK | Strengths | Cost/Risk |
| --- | --- | --- |
| **Per object / per record** | Limits ciphertext count per DEK | Large number of wrapped DEKs, more metadata/KMS calls |
| **Per tenant** | Better tenant isolation than a shared global key | One DEK may protect many tenant records |
| **Per data shard / dataset** | Balances management and speed | Blast radius depends on shard size |
| **Per service** | Fewer keys, easier management | Compromised key may impact multiple tenants |
| **Per session / ephemeral** | Short lifetime | Requires appropriate key schedule and session recovery |

**DEK granularity determines re-encryption volume.** With one DEK per record, you can generate a new DEK for each record. With one DEK per tenant, you must plan for all ciphertexts belonging to that tenant.

### Do Not Confuse DEK Version with Database Row Version

- **DEK version:** identifies the **key material** used for encryption.
- **KEK version:** identifies the key wrapping the DEK.
- **Schema version:** identifies the envelope/ciphertext structure.
- **Row revision / ETag:** detects **concurrent writers**.
- **Business version:** version of the business content.

These versions can change independently; store them separately to avoid migration errors.

## 6. Designing a Migratable Encrypted Data Format

Each ciphertext must contain or link to sufficient metadata to select the **exact key, nonce, algorithm, and AAD**. Do not rely solely on a `current-key` alias.

### Illustrative Envelope Example

~~~yaml
schemaVersion: "2"
tenantId: "tenant-a"
recordId: "invoice-0123"
rowRevision: 41
contentEncryption:
  algorithm: "AES-256-GCM"
  dekVersion: "dek-2026-v2"
  nonceEncoding: "base64"
  nonce: "<12-byte-nonce-encoded>"
  ciphertextAndTagEncoding: "base64"
  ciphertextAndTag: "<ciphertext-with-authentication-tag>"
  aadProfile: "billing-record-aad-v2"
keyEnvelope:
  wrappingAlgorithm: "provider-approved-wrap"
  kekResourceId: "billing-kek-v4"
  wrappedDekEncoding: "base64"
  wrappedDek: "<wrapped-dek-data>"
migration:
  targetDekVersion: "dek-2026-v2"
  migrationRevision: 3
  changeRequestRef: "change-approval-id"
~~~

**This is an illustrative schema**, not a KMS command or usable base64 values. Placeholders contain no real secret data.

### Which Fields Must Be Integrity-Protected?

Fields affecting **tenant, record ID, key version, algorithm, schema, and data scope** semantics must be bound by an integrity-checked design. With AES-GCM, **AAD (Additional Authenticated Data)** binds selected values into the authentication tag.

Example of an AAD profile:

~~~text
AAD = encodeCanonical(
    domain = "billing-record-encryption/v2",
    tenantId,
    recordId,
    dekVersion,
    rowRevision
)
~~~

**AAD is not secret**, but it **is authenticated during tag verification**. If an attacker alters tenant, ID, or version in the envelope without being able to forge a valid tag, decryption must fail.

### Canonical Encoding

Do not concatenate strings without unambiguous rules:

~~~text
["ab", "c"] -> "abc"
["a", "bc"] -> "abc"
~~~

Use length-prefixing, fixed-order schemas, or canonical serialization. If `rowRevision` or `dekVersion` changes during re-encryption, **you must compute new AAD when creating the new ciphertext**; you cannot alter metadata and keep the old tag.

### Key ID Is Not an Access Permission

An attacker can tamper with `dekVersion` if metadata is unprotected. Even without knowing the raw DEK, causing the application to choose the wrong key can leak error details or attack the wrong scope. The application must enforce **tenant/record authorization** before key lookup, verify the key ID belongs to the right domain, and always **verify the tag**.

## 7. AES-GCM During Re-encryption: Invariants That Must Not Be Broken

**AES-GCM** is an AEAD cipher: it produces ciphertext and an authentication tag protecting confidentiality and integrity of plaintext/AAD within the scheme's security bounds.

### 7.1. Use a Genuinely New DEK

**DEK-v2** must be a new key from a random source or a KDF with proper domain/version separation. You must not create `v2` by copying raw DEK-v1 or renaming an alias.

### 7.2. Nonces Must Never Repeat Under the Same Key

For GCM, **never reuse the same nonce with the same DEK**. A nonce may be public; the requirement is not keeping the nonce secret, but **managing uniqueness within a key's scope**.

- For systems using **96-bit random nonces**, assess collision probability and **bound invocations per key** per design/specification.
- For **counter-based nonces**, ensure non-overlapping allocation across writers, regions, restarts, and restores.
- During re-encryption, generate a nonce for **the new ciphertext**; do not copy the old nonce merely because you changed the DEK.
- **Random nonces do not provide an absolute guarantee of zero collisions.** High-volume systems require corresponding design and limits.

### 7.3. Verify the Tag Before Accepting Plaintext

The workflow must **decrypt and verify the tag** of the old ciphertext before using the plaintext as source data for the new encryption.

Some streaming APIs may output **plaintext chunk-by-chunk before verifying the final tag**. Do not write that data to trusted locations, send it over the network, or commit it as valid data **before authentication completes**. For large files, design staging/commit flows or standard chunked AEAD mechanisms so unauthenticated data is never released.

### 7.4. Never Mix Keys and Metadata

For a record:

~~~text
(ciphertext, tag, nonce, AAD profile, DEK version, wrapped DEK, KEK version)
~~~

must stay synchronized according to storage format. Never write **ciphertext_v2** while leaving `dekVersion=v1`, or update `rowRevision` out of sync with the AAD used.

### 7.5. Handle Errors Fail-Closed

**`AEADBadTagException`** or integrity verification errors must be treated as **untrusted data / wrong key or metadata**; never "try decrypting without checking the tag" to push migration forward.

Do not blindly iterate through every key in the store when one version fails; doing so pollutes audits, increases cost, and can create an oracle. Select keys via **controlled metadata** and handle errors accurately.

## 8. Algorithm to Re-encrypt a Single Record

A logical sequence:

1. **Authenticate and authorize** the job/service to process the record/tenant and use DEK-v1/v2.
2. **Read a consistent snapshot** of ciphertext_v1, nonce, tag, metadata, row revision, and wrapped DEK.
3. **Identify the exact old DEK** via key ID/version and IAM-authorized unwrap; do not guess keys.
4. **Decrypt + verify** ciphertext_v1 with AAD_v1; if it fails, **stop and quarantine the record**, do not overwrite.
5. **Generate or retrieve the new DEK** from a secure source with the exact target version. If each record has its own DEK, generate a new record-specific DEK.
6. **Create a new nonce** per AES-GCM policy and build AAD_v2 per new metadata.
7. **Encrypt plaintext** with DEK-v2, obtaining ciphertext_v2 and tag_v2.
8. **Wrap DEK-v2** with the policy-compliant KEK, or attach the proper key reference if material is service-managed.
9. **Validate the new data** via an approved mechanism (for example, test decrypt and verify checksum/value inside a secure zone).
10. **Commit atomically/conditionally** ciphertext, tag, nonce, wrapped DEK, version, and row revision; if revision changed, discard the stale output and retry with control.
11. **Write audit** metadata: key IDs, versions, record scope, revision, outcome; do not log plaintext/DEK.
12. **Limit/best-effort clear secret buffers**, checkpoint progress, and do not destroy DEK-v1 while dependencies remain.

~~~mermaid
sequenceDiagram
    participant J as Migration worker
    participant DB as Data store
    participant KMS as KMS/HSM
    participant AUD as Security audit
    J->>DB: Read ciphertext_v1 + metadata + revision
    DB-->>J: Record snapshot
    J->>KMS: Unwrap DEK-v1 with proper permissions
    KMS-->>J: DEK-v1 inside permitted processing boundary
    J->>J: AES-GCM Decrypt + VERIFY tag_v1
    Note over J: If tag invalid: quarantine, do not overwrite
    J->>KMS: Generate/Unwrap DEK-v2 + wrap per policy
    KMS-->>J: DEK-v2 + wrapped DEK-v2 (if API supports)
    J->>J: Create nonce_v2, AAD_v2 and AES-GCM Encrypt
    J->>DB: Conditional update WHERE revision = expected
    alt Valid revision
        DB-->>J: Commit succeeded
        J->>AUD: MIGRATION_SUCCEEDED + key versions
    else Concurrent writer occurred
        DB-->>J: Conflict, do not overwrite
        J->>AUD: MIGRATION_CONFLICT + retry
    end
~~~

**Do not place plaintext into temporary databases/queues** just for migration convenience. If staging is needed for large files, design a protected staging zone and never expose unverified data.

## 9. Four Data Migration Strategies When Rotating DEK

| Strategy | How It Works | Advantages | Limitations |
| --- | --- | --- | --- |
| **New-write-only** | New data uses DEK-v2; old data stays on v1 | Lightweight cutover, low I/O | Depends on keeping DEK-v1 long-term |
| **Lazy re-encryption** | When a record is read/written, convert ciphertext to v2 | Spreads load with actual access | Rarely accessed records are not migrated |
| **Bulk/background re-encryption** | Workers scan v1 records and re-encrypt in batches | Measurable progress, clear deadline | I/O/CPU/KMS cost and contention risk |
| **Emergency migration** | Prioritizes high-risk objects on suspected DEK leak | Limits new use, reduces ongoing exposure | Does not undo already-leaked secrets; impacts availability |

### 9.1. Is New-Write-Only a Successful Rotation?

It may mean **cutover for new use is complete**, but **historical migration is incomplete** if policy requires all data to move to v2. Reporting must distinguish these two milestones.

### 9.2. Lazy Migration May Never Finish

Cold archive data may remain on v1 for years. If there is a deadline to destroy DEK-v1, combine it with a **batch sweep** or retain legacy decrypt per approved retention.

### 9.3. Bulk Migration Needs Resource Bounds

Do not launch a job that reads the entire database, decrypts millions of records simultaneously, and writes them back. Use **batching, checkpoints, backpressure, retries, rate limits, canaries, and circuit breakers**.

### 9.4. Emergency Migration Does Not Replace Incident Response

Upon DEK exposure, investigate already-copied ciphertexts and where the DEK remains, not merely start a re-encrypt worker. Depending on the situation, prioritize **isolating permissions, revoking credentials, and preserving evidence** before migrating.

## 10. Online Rotation: Dual-Read, Single-Write, and Cutover

When the system must continue serving requests during migration, a typically safe strategy is:

1. **Prepare readers:** first deploy readers able to decrypt **both key versions v1 and v2** according to metadata.
2. **Create DEK-v2:** generate new material, configure KMS/HSM, policy, and key inventory, and test on authorized data.
3. **Switch writers:** once readers are ready, writers encrypt **new data only with v2**.
4. **Migrate legacy records:** run lazy/bulk re-encryption without disrupting production writers.
5. **Stop old new-use:** block old writers from continuing to produce v1 ciphertexts, including un-updated service instances/caches/regions.
6. **Retain old decrypt:** keep v1 decrypt/unwrap permissions only within approved scope and duration.
7. **Retire v1:** only when dependent data, archives, and backups have been addressed.

~~~mermaid
flowchart TD
    P[Preflight: DEK-v2 + IAM + readers ready] --> D[Dual-read: support v1 and v2 per metadata]
    D --> W[Single-write: new output uses v2 only]
    W --> M[Migration worker re-encrypts v1 records]
    M --> V[Reconcile progress and test restores]
    V --> Q{Any ciphertexts/backups still using v1?}
    Q -->|Yes| M
    Q -->|No| R[Stop legacy decrypt and revoke v1 permissions]
    R --> H[Destroy v1 material once retention/approval met]
    X[Severe compromise] -.-> IR[Separate emergency isolation and incident response]
~~~

### Why Never Allow Writers to Fall Back from v2 to v1?

If v2 fails or KMS returns an error, having the application **silently revert to v1** can produce more ciphertexts under an expired or suspected-compromised key. Policy should usually **fail closed** or use an explicitly approved, audited, bounded rollback mechanism.

**Routing rollback is not data rollback:** if v2 has already encrypted new records, reverting writers to v1 must still preserve the ability to decrypt v2 ciphertexts.

## 11. Concurrency: Preventing Overwriting Concurrently Updated Records

Suppose a migration worker reads an invoice at `revision=41`, while a business request updates that invoice to `revision=42` and encrypts it with v2. If the migration worker goes ahead and **overwrites the v2 ciphertext with old plaintext from revision 41**, the updated data is lost.

### Using Optimistic Concurrency / CAS

A conditional update may look like:

~~~sql
-- Illustrative SQL; transaction/encoding syntax varies by database.
UPDATE encrypted_records
SET
    ciphertext_and_tag = :new_ciphertext_and_tag,
    nonce = :new_nonce,
    aad_profile = :new_aad_profile,
    dek_version = :new_dek_version,
    wrapped_dek = :new_wrapped_dek,
    kek_version = :new_kek_version,
    revision = revision + 1
WHERE
    id = :record_id
    AND tenant_id = :tenant_id
    AND revision = :expected_revision
    AND dek_version = :expected_old_dek_version;
~~~

**Only when updated rows equal exactly 1 is that record migration considered committed.** If 0 rows matched, the record may have been migrated, deleted, or modified by another writer. The worker must **re-read and re-evaluate**, never retry with a blind overwrite.

### What Must Commit Together

- Ciphertext and authentication tag.
- Nonce/IV.
- AAD profile and AAD metadata if stored.
- DEK ID/version and matching wrapped DEK/KEK version.
- Database revision and migration/checkpoint state if part of the transaction.

A database record can hold sufficient metadata for atomic updates. With object storage and separate metadata, use **versioned objects + manifest/pointer commits** so readers never see new ciphertext alongside an old key reference.

### Row Revision in AAD

If **revision is an AAD field**, the worker must generate the ciphertext with **the new revision** before committing. Upon successful update, the stored revision must **match the number included in the AAD**. If the update conflicts, the encryption output built for the old revision is invalid and must be discarded.

### Avoiding Races with Deletion and Retention

If a record was just deleted per policy, migration must never "resurrect" the record with a re-encrypted entry. **Tombstone/legal hold/retention** states belong in the predicate or a controlled state machine.

## 12. Batching, Retries, and Idempotency

Production data re-encryption is typically a **long-running migration job that can stop and resume**.

### 12.1. Checkpoints

Store progress by **record ID, partition, key version, and revision**, not merely "90% processed". If data is continuously inserted/updated, totals need a **clear definition**: initial snapshot count, remaining v1 ciphertexts, or completed work count.

### 12.2. Idempotency

A valid retry must never corrupt data:

~~~text
If record is already at target DEK v2 with valid metadata:
    skip or verify per policy
If record is at DEK v1:
    decrypt-verify + encrypt + conditional commit
If record revision changed during processing:
    discard uncommitted output, re-read and evaluate
If record has tag error:
    quarantine, do not "fix" by bypassing checks
~~~

Every **re-encryption with AES-GCM** requires a proper nonce; do not reuse an encryption result from a record whose plaintext/AAD changed, except in a safely designed retry of **the exact same immutable result**.

### 12.3. Retry/Backoff

KMS timeouts, quota limits, session exhaustion, and transient network failures can be retried with **backoff, jitter, and attempt caps**. **Authentication tag, tenant mismatch, missing key, and policy deny** errors must not be retried infinitely as network glitches.

### 12.4. Dead-Letter / Quarantine

Write reference, reason code, and state into an incident queue **containing no plaintext/DEK**. Enable operators to resolve malformed metadata or invalid data via an audited workflow rather than silently dropping records from a "100% migrated" report.

## 13. Java 11+: Re-encrypting a Record Using Two Different DEKs

The Java example below uses JCA/JCE to illustrate:

- AES-256-GCM for v1 and v2 ciphertexts.
- Two **separately generated DEKs** via `KeyGenerator`/`SecureRandom`.
- AAD containing **tenant, record ID, DEK version, and row revision** in length-prefixed form.
- Tag verification in `Cipher.doFinal()` **before** encrypting data under v2.
- Generating a new 12-byte nonce and 128-bit authentication tag.
- `AtomicReference.compareAndSet` to simulate a **conditional commit** on **an in-memory record**.

**This is an educational example; do not use directly as production migration.** Keys sit in JVM memory without KMS wrapping; `AtomicReference` does not replace database transactions or coordinate concurrent writers across machines.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicReference;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class DekReencryptionDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final String CIPHER = "AES/GCM/NoPadding";

    static final class EncryptedRecord {
        final String tenantId;
        final String recordId;
        final String dekVersion;
        final long revision;
        final byte[] nonce;
        final byte[] ciphertextAndTag;

        EncryptedRecord(String tenantId, String recordId,
                        String dekVersion, long revision,
                        byte[] nonce, byte[] ciphertextAndTag) {
            this.tenantId = tenantId;
            this.recordId = recordId;
            this.dekVersion = dekVersion;
            this.revision = revision;
            this.nonce = nonce.clone();
            this.ciphertextAndTag = ciphertextAndTag.clone();
        }
    }

    static SecretKey newAes256Dek() throws GeneralSecurityException {
        KeyGenerator kg = KeyGenerator.getInstance("AES");
        kg.init(256, RNG);
        return kg.generateKey();
    }

    // Canonical AAD: each string is length-prefixed before UTF-8 bytes.
    static void field(DataOutputStream out, String value)
            throws java.io.IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    static byte[] aad(EncryptedRecord record)
            throws java.io.IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(buffer);
        field(out, "billing-record-v1");
        field(out, record.tenantId);
        field(out, record.recordId);
        field(out, record.dekVersion);
        out.writeLong(record.revision);
        out.flush();
        return buffer.toByteArray();
    }

    static EncryptedRecord encrypt(
            String tenant, String id, String dekVersion,
            long revision, byte[] plaintext, SecretKey dek)
            throws Exception {

        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);

        // Metadata is authenticated together with ciphertext.
        EncryptedRecord context = new EncryptedRecord(
                tenant, id, dekVersion, revision, nonce, new byte[0]);

        Cipher cipher = Cipher.getInstance(CIPHER);
        cipher.init(Cipher.ENCRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad(context));
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        return new EncryptedRecord(
                tenant, id, dekVersion, revision, nonce, ciphertextAndTag);
    }

    static byte[] decrypt(EncryptedRecord record, SecretKey dek)
            throws Exception {
        Cipher cipher = Cipher.getInstance(CIPHER);
        cipher.init(Cipher.DECRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, record.nonce));
        cipher.updateAAD(aad(record));

        // doFinal verifies the GCM tag; never use plaintext
        // before doFinal returns successfully.
        return cipher.doFinal(record.ciphertextAndTag);
    }

    public static void main(String[] args) throws Exception {
        SecretKey dekV1 = newAes256Dek();
        SecretKey dekV2 = newAes256Dek();

        byte[] original = "invoice-demo-only"
                .getBytes(StandardCharsets.UTF_8);

        try {
            EncryptedRecord oldRecord = encrypt(
                    "tenant-a", "invoice-0123", "dek-v1",
                    41L, original, dekV1);

            // Simulate a DB-managed record.
            AtomicReference<EncryptedRecord> slot =
                    new AtomicReference<>(oldRecord);

            EncryptedRecord snapshot = slot.get();

            // 1. Verify ciphertext v1 before accepting plaintext.
            byte[] plaintext = decrypt(snapshot, dekV1);
            EncryptedRecord next;
            try {
                // 2. Re-encrypt with DEK-v2 key material + new nonce.
                // Revision 42 is included in the new AAD.
                next = encrypt(snapshot.tenantId, snapshot.recordId,
                        "dek-v2", snapshot.revision + 1,
                        plaintext, dekV2);
            } finally {
                Arrays.fill(plaintext, (byte) 0);
            }

            // 3. Commit only if snapshot has not been replaced.
            boolean committed = slot.compareAndSet(snapshot, next);
            if (!committed) {
                throw new IllegalStateException(
                        "Concurrent update: must reread, not overwrite");
            }

            // 4. Verify the new record with the exact key/metadata.
            byte[] verified = decrypt(slot.get(), dekV2);
            try {
                System.out.println("Migration committed: " + committed);
                System.out.println("Content preserved: "
                        + MessageDigest.isEqual(original, verified));
                System.out.println("New DEK version: "
                        + slot.get().dekVersion);
            } finally {
                Arrays.fill(verified, (byte) 0);
            }

            // 5. Same ciphertext with tampered tenant metadata
            // must be detected by the GCM tag.
            EncryptedRecord tampered = new EncryptedRecord(
                    "tenant-b", next.recordId, next.dekVersion,
                    next.revision, next.nonce, next.ciphertextAndTag);
            try {
                decrypt(tampered, dekV2);
                throw new AssertionError("Tampered AAD accepted");
            } catch (AEADBadTagException expected) {
                System.out.println("Wrong tenant metadata: rejected");
            }

            // Do not log plaintext, raw keys, or nonces as secrets.
            // Production also needs wrapped DEK + KEK ID, DB transactions,
            // IAM, key inventory, retry/rollback, audit, and backups.
        } finally {
            Arrays.fill(original, (byte) 0);
        }
    }
}
~~~

**Expected output:**

~~~text
Migration committed: true
Content preserved: true
New DEK version: dek-v2
Wrong tenant metadata: rejected
~~~

### What the Example Gets Right

- **v1 and v2 use two newly generated `SecretKey` instances**; not merely an alias rename.
- **Plaintext is never used before GCM `doFinal()` succeeds**.
- **AAD binds tenant, record, DEK version, and revision**.
- **A new nonce** is generated for the new ciphertext.
- **CAS** rejects migration output if the snapshot changed.
- Includes a **negative test** for wrong-tenant metadata.

### Limitations That Must Not Be Overlooked

1. `AtomicReference` protects only **a single object inside the same process**. Production needs DB transactions/optimistic locking or a versioned object store.
2. **There is no wrapped DEK** or KMS/HSM in the demo. In production, DEK-v1/v2 must be provisioned and protected per key policy, with clear links to KEK/version.
3. `SecureRandom` + random 96-bit nonces **do not guarantee zero collisions at arbitrary scale**. Production must define invocation limits and the proper nonce strategy.
4. Lacks business authorization, storage-level tenant isolation, IAM, retention, writer fencing, or distributed transactions.
5. `Arrays.fill` is only **best effort**; the JVM/JCE may retain array copies or key material inside providers.
6. Comparing `original` and `verified` simulates **consistency for a single migration step**; it does not replace restore tests, large payloads, or legacy algorithms.
7. The demo encrypts the entire record in RAM. Large objects require **authenticated streaming staging designs** and committing only after full verification.
8. If DEK-v1 was compromised, the example **does not address** old ciphertexts/backups already copied by an attacker.

## 14. KMS/HSM and Permissions Required for Migration

A migration worker may have to **read data, unwrap the old DEK, wrap the new DEK, and update ciphertext**. That is a high-risk combination of permissions.

### Least-Privilege Permission Model

| Principal/Role | Permissions That May Be Needed | Should Not Have by Default |
| --- | --- | --- |
| **Key owner** | Approve purpose, scope, and migration plan | Raw DEKs or `Decrypt` permissions across all data |
| **Key custodian** | Create/rotate keys, configure HSM/KMS policies | Permission to read business data plaintext |
| **Migration worker** | Read targeted ciphertexts, `Unwrap` v1, use/obtain DEK v2, write targeted records | Export KEK, modify IAM, or read all tenants |
| **Application writer** | Encrypt new data with v2 | Continue encrypting under v1 against policy |
| **Application reader** | Decrypt v1/v2 properly during transition | Brute-force across keys or bypass tenant authorization |
| **Security approver** | Review and approve high-risk operations | Unilaterally execute or export secrets |
| **Auditor** | Read change/usage evidence | Delete logs, access plaintext DEKs |

### Indirect Permissions

An admin without direct `Unwrap` who is permitted to **modify key policies/grants** can still construct an access path. Consider `CreateGrant`, role trust, service identities, deployment workflows, and log-disabling permissions.

### What Does an HSM Protect?

A **non-exportable KEK** can stay inside an HSM/KMS, but when a service `Unwrap`s a DEK and receives the raw DEK on a host, **the plaintext DEK has left the boundary** by design. You must protect memory, crash dumps, secret logging, caches, and lifetime.

Do not assume every KMS exposes identical `ReEncrypt`, `GenerateDataKey`, or `DeriveKey` APIs. How DEKs are created/wrapped and throughput costs depend on **provider, key type, and supported mechanisms**.

## 15. DEK Classification and Selecting the New Key

### 15.1. Dedicated DEK per Object

If each object has its own wrapped DEK, you can:

1. Generate a new DEK for that object.
2. Decrypt the object with the old DEK.
3. Encrypt with the new DEK, wrap it, and update the envelope.
4. Discard the raw DEK upon completion.

Advantage: easy to limit blast radius and migrate per object. Challenge: high volume of DEKs/wrapped metadata and many KMS API calls.

### 15.2. Shared DEK for a Dataset/Tenant

If an entire tenant uses **one DEK-v1**, all tenant ciphertexts encrypted under that key may depend on v1. After cutover, ensure writers no longer use v1; migration must track and convert every ciphertext.

**Do not destroy v1 merely because 99.9% of records are finished**: the remaining records may hold critical data or belong to infrequently accessed archives.

### 15.3. DEK Derived from a Master Key

A system may derive subkeys from a master secret using a standard KDF and context. If the **master is compromised**, merely deriving `DEK-v2` with a different label from **the same old master** does not mitigate the risk. When compromise containment is needed, replace the master and redesign dependencies.

### 15.4. Key Inequality Is Not a Sufficient Security Test

Two DEKs generated separately via a secure CSPRNG have a negligible probability of colliding, yet **you should not verify security by generating a few hundred keys and comparing bytes**. Verify **entropy source, provider, key provenance, key usage, and IAM**.

## 16. Handling Plaintext Safely During Migration

Re-encryption requires a step involving plaintext, so the processing scope must be tightly constrained.

### Practical Controls

- Workers run under a **dedicated identity**, hardened network/host, and specific tenant/dataset scope.
- **Never log plaintext, DEKs, KEKs, HSM PINs, credentials, or sensitive payloads**.
- Never push plaintext into job queues, dead-letter topics, monitoring traces, core dumps, or crash reports.
- Limit **buffer lifetimes**; where supported by the environment, use memory regions and libraries with suitable guarantees.
- Verify **auth tag before releasing plaintext**; for large files, use protected staging.
- Set TTL and usage limits on cached plaintext DEKs; plan cache invalidation during compromises.
- Upon job completion or permission revocation, revoke grants, credentials, and clean up temporary data.
- Worker backups/observability must also be included in the threat model.

**Java `Arrays.fill` does not guarantee clearing every copy in heap/native memory.** Never claim "complete zeroization" merely because an array was zeroed. If the design cannot tolerate raw DEKs on the host, consider **cryptographic operations inside the boundary** or a data service/TEE/HSM architecture aligned with your threat model and capabilities.

### Can an HSM Re-encrypt Data Itself Without Exposing Plaintext?

Some services offer APIs that transform **ciphertexts of provider-managed keys** without returning plaintext to the client. However, **never equate** a KMS re-encrypt API with migrating a database record encrypted **with an application-side DEK**. Many APIs handle only **wrapped keys or ciphertexts encrypted directly under KMS keys**.

If claiming plaintext never leaves the HSM, specify the exact **algorithm, API, size limits, and boundary** supporting that claim.

## 17. Large Data, Object Storage, and Stream Encryption

For small records, decrypting entirely in memory and re-encrypting is straightforward. For **multi-GB files**, that approach is impractical.

### 17.1. Avoid Exposing Plaintext Before Verification

In AES-GCM with a single tag for the entire file, **the tag may only be checked at the end of the stream**. An API might stream decrypted plaintext chunks before verification completes. Do not send those chunks to users or overwrite original data before authentication succeeds.

Possible solutions:

- Read ciphertext into a **protected staging area**, decrypt, and **commit output** only after tag verification.
- Use **chunked AEAD framing** that has been designed and reviewed: each chunk has its own nonce/tag binding **sequence, offset, total chunk count, file ID, and end-of-message**.
- Use an encryption service with an appropriate **stream/file model** and integrity proofs; do not invent an ad-hoc chunk concatenation scheme.

### 17.2. Object Versioning

For versioned object stores:

1. Read object version `old-etag` and metadata.
2. Create a **new object version** encrypted under v2.
3. Verify v2 against the exact key/AAD/tag.
4. Swap the pointer/manifest only if `old-etag` or revision is still valid.
5. Retain or clean up old versions according to retention and incident policy.

Do not delete object version v1 just because the pointer moved to v2; **snapshots, replication, backups, and legal holds** may still require evaluation.

## 18. Backups, Archives, and Disaster Recovery

DEK-v1 may still be needed long after the production database has migrated every record to v2.

### Commonly Forgotten Places

- Database snapshots / point-in-time recovery.
- Old object versions, cold archives, and cross-region replicas.
- Backups of wrapped DEKs, KEKs, or key handles.
- Partner exports/extracts retained per policy.
- Copies preserved for investigation, legal hold, or evidence.
- Replicas / CDC streams and disaster recovery environments.

### Three Backup Governance Strategies

| Strategy | Benefit | Cost/Risk |
| --- | --- | --- |
| **Keep DEK-v1 decrypt-only through backup retention** | Old backups remain restorable | Keeps old secrets longer; strict access control and audits needed |
| **Re-encrypt/rewrite backups** | Can reduce dependence on DEK-v1 | Very resource-intensive; complex consistency and retention |
| **Create new v2 backups, expire v1 backups on schedule** | Simpler when retention allows | Waiting period still requires DEK-v1; must test restores |

**Destroy DEK-v1** only once you have verified all ciphertexts and backups still requiring v1 decryption **have been migrated or no longer have retention obligations**. Never rely on "0 KMS Unwrap calls in 30 days" to conclude no dependencies remain: old data may simply be cold, or the DEK may sit in cache.

### Restore Drills

Conduct controlled recovery drills on representative backups. Check **exact DEK/KEK versions, nonce/AAD/tag, metadata, and permissions**. Do not merely verify that backup files exist in storage.

## 19. Multi-Region, Replication, and Consistency

A multi-region deployment can have differing writers:

- Region A switches to v2; Region B still caches v1 configuration.
- Record v2 replicates to a reader that only knows v1.
- Aliases / KMS key versions have differing semantics across regions.
- Migration jobs in two regions simultaneously read v1 and write different v2 outputs with different nonces.
- Slow replicas can reintroduce **v1 ciphertexts** into read paths after cutover.

### Recommended Controls

1. **Reader-first deployment:** all readers must understand v2 format/keys before writer cutover.
2. **Writer fencing:** prevent old writers from creating v1 ciphertexts after the policy cutoff.
3. **Versioned metadata:** every record explicitly states its DEK/KEK version and AAD profile.
4. **Concurrency control:** use revisions/ETags/transactions suited to the actual storage engine.
5. **Migration leases or work partitioning:** avoid multiple workers writing the same record; CAS remains the final guardrail.
6. **Observability per region:** measure new-use output by key version and remaining v1 records.
7. **Fail closed:** if a reader lacks permission for the required key version, return a controlled error; do not guess/fall back outside policy.

**Alias consistency does not equal data consistency.** Key lookups, DB commits, object manifests, and regional replicas must be verified separately.

## 20. Incident Response When Rotating DEK Due to Compromise

If there are signs DEK-v1 was exposed, the workflow cannot simply be "run a re-encrypt job".

### Runbook

1. **Confirm and classify:** was the raw DEK, wrapped DEK, KEK, KMS credential, app cache, or backup accessed?
2. **Isolate exposure paths:** revoke credentials/grants, block misbehaving services, consider suspending KEK or DEK workflows balancing availability/risk.
3. **Preserve evidence:** KMS/HSM events, app logs, key inventory, ciphertext versions, backup access, and approvals.
4. **Contain impact:** which tenants, records, files, snapshots, and versions does DEK-v1 protect?
5. **Generate DEK-v2 from a trusted source:** if the flaw came from weak RNG or a compromised KDF/master, fix the root cause before regenerating.
6. **Switch new-use to v2:** block v1 writers, update IAM, tests, and key routing.
7. **Prioritize re-encryption:** sensitive or likely-accessed data first; enforce integrity verification and concurrency control.
8. **Assess historical exposure:** data already stolen as v1 ciphertext does not become safe again merely by migrating.
9. **Handle backups/replicas:** decide retention/re-encryption/deletion per legal obligations and recovery needs.
10. **Revoke/destroy per policy:** do not destroy v1 while restores or legal holds require it; if v1 is compromised, legacy decrypt must be tightly controlled.
11. **Post-incident review:** evaluate notifications, IAM/cache policy updates, plaintext protection, and logging improvements.

### Scenarios to Distinguish

- **KEK compromised, DEK uncertain:** evaluate whether the adversary obtained wrapped DEKs, which unwrap calls occurred, and data scope.
- **Raw DEK compromised:** assess ciphertexts under that DEK and re-encryption scope.
- **Digital signing key compromised:** address signatures/trust; do not confuse with DEK re-encryption.
- **Shared HMAC secret compromised:** replace MAC keys on all parties, inspect replay and message authenticity.
- **KDF master compromised:** subkeys v2 derived from the old master may remain insecure.

## 21. Auditing and Measuring Migration Progress

**Migration completed** must be an evidenced state, not just a dashboard showing 100%.

### Sample Audit Event

~~~yaml
schemaVersion: "1"
eventType: "DEK_REENCRYPT_RECORD_COMMITTED"
requestId: "migration-2030-0071"
recordRef: "invoice-0123"
tenantScope: "tenant-a"
source:
  dekVersion: "dek-v1"
  rowRevision: 41
target:
  dekVersion: "dek-v2"
  rowRevision: 42
  kekReference: "billing-kek-v4"
decision:
  policyRevision: "dek-rotation-policy-v3"
  approvalRef: "approved-migration-id"
execution:
  actor: "billing-dek-migration-worker"
  result: "SUCCESS"
  providerEventRef: "kms-request-id"
eventTimeUtc: "2030-05-10T10:00:00Z"
~~~

Never record **DEK/KEK bytes, plaintext, HSM PINs, KMS tokens, or sensitive personal data** in events. `recordRef` should have a pseudonymization policy and matching query access controls.

### Key Metrics

| Metric | Why Needed |
| --- | --- |
| Share of **new writes** using DEK-v2 | Proves writer cutover |
| Count of ciphertexts still on `dekVersion=v1` | Tracks unmigrated dependencies |
| Records migrated per hour | Estimates load and progress |
| Conflict/CAS retry rate | Detects writer contention |
| GCM authentication failure count | Detects bad tags, corrupted data, or wrong metadata |
| KMS `Unwrap`/`GenerateDataKey` latency and failures | Assesses health/cost |
| Plaintext buffer/cache policy violations | Detects key and data exposure risks |
| Backup/DR dependency count | Determines when old keys may be retired |
| Old-key new-use attempts after cutover | Detects un-upgraded instances or bypasses |
| Quarantine/dead-letter size | Ensures failed records are not hidden |
| Audit correlation coverage | Proves job/KMS/storage events link properly |

**Counting remaining v1 records must include low-visibility locations** such as archives, backup copies, and old object versions if the policy scope covers them.

## 22. Testing Before and After Re-encryption

### 22.1. Functional Tests

1. **Round trip:** Decrypt v1 → encrypt v2 → decrypt v2, verify exact match of plaintext/business object.
2. **Wrong DEK:** wrong key must fail; corrupted output must never be accepted.
3. **Wrong AAD:** altering tenant/record ID/key version/revision must make tag verification fail.
4. **Tampered ciphertext/tag:** flipping one bit must be detected per AEAD guarantees.
5. **Empty/large/binary payloads:** empty data, Unicode, binary blobs, large files, and edge cases.
6. **Nonce management:** ensure non-overlapping strategy; verify partitioning/counters/limits match design.
7. **Metadata atomicity:** never produce v2 ciphertext tagged with `dekVersion=v1`.
8. **DB revision conflict:** if a writer modifies a record between read and commit, migration does not overwrite it.
9. **Retry crash:** worker dying before/after commit can resume idempotently.
10. **Object version restore:** reader selects the exact ciphertext and key per manifest.

### 22.2. Security Tests

1. **Cross-tenant:** migration worker cannot decrypt/copy records belonging to tenants out of scope.
2. **Key permissions:** unauthorized principals are denied `Unwrap` v1 or use of v2 by KMS/HSM.
3. **Key state:** suspended/deactivated keys cannot be used for policy-violating new-use.
4. **No secret logging:** scan test logs with sample secrets; zero DEKs, plaintext, tokens, or HSM PINs.
5. **Provider bypass:** calling KMS directly outside the workflow cannot bypass IAM.
6. **Fail closed:** tag failures, wrong metadata, or policy denials never produce v2 output.
7. **Backup access:** unauthorized operators cannot arbitrarily restore data/keys.
8. **Rewrap vs. re-encrypt:** prove raw DEK v2 differs from v1 and ciphertext genuinely changed.

### 22.3. Operational Tests

1. **Canary migration** on a representative dataset.
2. **Latency/throughput** under normal and peak load.
3. **Quotas/rate limits** of KMS/HSM, DB, and object store.
4. **Restart/failover** while a job is decrypting, encrypting, or committing.
5. **Multi-region version skew** and replica lag.
6. **Backup restore drills** with both v1 and v2 records.
7. **Routing rollback** after v2 data already exists.
8. **Destruction readiness:** prove key v1 cannot be deleted while dependencies remain.
9. **Audit verification:** decisions, provider executions, DB commits, and failures correlate accurately.
10. **Compromise tabletop:** if DEK-v1 leaks, the runbook genuinely locates all dependent ciphertexts.

## 23. Case Study: Billing Rotating Tenant DEK from v1 to v2

### 23.1. Background

`billing-platform` uses one DEK for `tenant-a` invoice data, wrapped under a KEK in KMS. DEK-v1 reaches rotation due date. The system has **5 million records**, 3 application regions, database replicas, and scheduled backups. Numbers illustrate deployment scale only.

Requirements:

- Do not take down the entire service during migration.
- Data remains readable/writable across ready regions.
- Do not lose ongoing invoice updates.
- Every ciphertext carries accurate DEK version metadata.
- Backups remain restorable before destroying v1.
- Audit records prove progress and access permissions.

### 23.2. Deployment Plan

**Phase A — Design and Preflight**

- Key owner approves cryptoperiod, purpose, and deadline.
- Custodian creates DEK-v2 via KMS/HSM from a proper source and updates key inventory.
- Readers support v1/v2, verify AEAD, and validate key versions.
- Verify IAM: migration worker scopes strictly to the tenant; new writers lose permission to create v1 ciphertexts after cutover.
- Test restoring a backup and verify object/row versions.

**Phase B — New-Write Cutover**

- Roll out version configuration across all regions in a controlled manner.
- Switch writers to DEK-v2.
- Audit actual `dekVersion` on newly created data, not just "alias updated" logs.
- Block or quarantine requests still creating v1 against policy.

**Phase C — Bulk Re-encryption**

- Workers fetch v1 batches by partition, reading ciphertext + revision.
- Decrypt and verify tag with DEK-v1; quarantine on failure.
- Encrypt with v2, new nonce, and AAD over tenant/ID/revision.
- Commit atomically via CAS; re-read record on conflict.
- Checkpoint progress, throttle KMS/DB, and track remaining v1 count.
- Never create queues carrying plaintext.

**Phase D — Verification and Retirement**

- Reconcile across the entire dataset, replicas, and in-scope archives/backups.
- Test reading sample v2 ciphertexts and restoring old backups.
- Publish migration report and set legacy decrypt policy for v1.
- Approve DEK-v1 destruction only when **all retention dependencies expire**.

### 23.3. Illustrative Race Scenario

~~~text
10:00:00  Worker reads invoice-0123 revision=41, DEK-v1
10:00:01  API user updates invoice-0123 -> revision=42, DEK-v2
10:00:02  Worker re-encrypts snapshot revision=41
10:00:03  Worker UPDATE ... WHERE revision=41 -> 0 rows
10:00:04  Worker discards uncommitted output and re-reads revision=42
10:00:05  Record is already DEK-v2 -> skip
~~~

**Without `WHERE revision=41`, revision 42 could have been overwritten with stale content.** This is a **lost-update bug**, not an AES flaw.

### 23.4. When v1 Is Suspected Compromised Mid-Migration

Do not continue the scheduled rotation workflow automatically. Open a **separate incident response**, isolate old permissions, identify potentially exposed data/backups, and prioritize high-risk scopes. The system may need controlled decrypt-only v1 access for legitimate recovery during incident handling.

## 24. Common Design Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Changing `dekVersion=v2` without changing material | No real DEK rotation occurred | Generate new DEK and verify provenance |
| Only rewrapping under a new KEK after DEK leak | Adversary still holds old raw DEK | Rotate DEK, re-encrypt, remediate history |
| Re-encrypting while reusing nonce against policy | Can break AES-GCM security | New nonce / proper per-key nonce management |
| Ignoring GCM tag to "rescue data" | Accepts untrusted plaintext | Fail closed, quarantine, and investigate |
| Streaming unverified plaintext into new DB | Moves unauthenticated data into trusted zone | Stage/commit only after verification |
| Changing only ciphertext while keeping old key version/tag/nonce | Data unreadable or integrity broken | Atomic envelope update |
| Non-canonical AAD concatenation | Can confuse tenant/context | Length-prefix / standard encoding |
| Reading v1 and overwriting without revision check | Lost update with concurrent writers | CAS / ETag / transaction |
| Deleting DEK-v2 on rollback after real v2 writes exist | Cannot decrypt v2 records | Retain v2 per dependency |
| Silently falling back to DEK-v1 when v2 fails | Continues using expired or compromised key | Fail closed and approved rollback |
| Running bulk migration over an entire table at once | Overloads DB/KMS and impacts SLAs | Batch, throttle, checkpoint |
| Retrying tag failures infinitely | Masks corrupted data or wrong metadata | Quarantine and incident triage |
| Logging plaintext or raw DEK for debugging | Opens a new data/key leak channel | Metadata-only audit and redaction |
| Destroying DEK-v1 once primary DB has no v1 left | Backups/archives may still require it | Dependency inventory and restore drills |
| Using alias instead of actual key ID/version | Hard to trace encryption material | Versioned envelope/manifest |
| Secondary-region writers keep using v1 | New-use rotation remains incomplete | Multi-region readiness and fencing |
| Forgetting raw DEK caches after suspension | Decryption can continue outside KMS | Cache policy, incident containment |
| Skipping empty/binary/large payload tests | Migration may corrupt payloads | Round-trip and integration tests |
| Believing re-encrypt revokes already-stolen data | Flawed threat model | Evaluate old copies and notifications |
| Calling automatic KEK rotation "DEK re-encryption" | Misreports protection level | Distinguish material version from data migration |
| Deriving DEK-v2 from a compromised master | New key remains derivable | Replace master and evaluate descendants |
| Treating `0 KMS decrypts` as zero legacy data left | DEK cached or archive untouched | Inventory actual ciphertexts/backups |

## 25. Production Checklist for Re-encrypting Data When Rotating DEK

1. **Scope:** which data is DEK-v1 encrypting: per record, tenant, shard, backup, and archive?
2. **Trigger:** is this scheduled rotation, nonce/usage limits, broken algorithm, or suspected key compromise?
3. **Threat model:** was the raw DEK/KEK/master exposed or only a credential? Did the adversary already copy historical data?
4. **Key provenance:** is DEK-v2 genuinely new material from an appropriate CSPRNG/KMS/HSM?
5. **Purpose:** is the DEK strictly for data encryption, separated from KEK/signing/HMAC/agreement keys?
6. **KMS/HSM:** does the worker have least-privilege permissions to unwrap old DEKs and use/wrap new DEKs without modifying grants?
7. **Envelope:** does it include key ID/version, algorithm, nonce, tag, wrapped DEK, KEK ID/version, AAD profile, and schema version?
8. **AAD:** are tenant/record/key version/revision canonically encoded and authenticated?
9. **GCM nonce:** is there a uniqueness strategy under the same key accounting for concurrency, regions, restarts, and usage limits?
10. **Decrypt-verify:** is old plaintext accepted only after tag verification succeeds; do tag failures go to quarantine?
11. **Plaintext:** are RAM/cache/temp files bounded, never logged or pushed to queues?
12. **Reader readiness:** do readers understand both v1 and v2 before writer cutover?
13. **Single-write:** do new writers create only v2 ciphertexts; are v1 writers fenced/blocked?
14. **Concurrency:** do CAS/transactions/ETags prevent overwriting business updates or tombstones?
15. **Atomic commit:** are ciphertext, nonce, tag, DEK version, wrapped DEK/KEK version, and revision updated together?
16. **Idempotency:** do retries after crashes/timeouts avoid plaintext mismatches or overwriting newer records?
17. **Batching:** are checkpoints, throttling, jitter/backoff, quarantine, and well-defined progress metrics in place?
18. **Large objects:** are safe AEAD staging/streaming used without exposing plaintext prior to verification?
19. **Performance:** have CPU/I/O, KMS quotas, cache impact, replica lag, and latency been measured?
20. **Multi-region:** are stale readers/writers and key version consistency handled?
21. **Audit:** are source/target versions, actor, scope, approval, outcome, and provider events logged without secrets?
22. **Negative tests:** are wrong keys, wrong tenant/AAD, tampered tags, suspended keys, and wrong-purpose operations all rejected?
23. **Data consistency:** have round-trip/semantic checks and sample restores passed across diverse payloads?
24. **Rollback:** if v2 already produced real output, is v2 decryption preserved even on application rollback?
25. **Backup/DR:** have snapshots/archives/object versions and DEK-v1 retention strategies been inventoried?
26. **Compromise:** if raw DEK-v1 leaks, are incident response, old ciphertext assessment, and copied-data checks ready?
27. **Deactivation:** is new-use of v1 blocked while approved legacy decryption remains controlled?
28. **Destruction:** is there evidence of zero remaining dependencies + owner approval before destroying v1 and its copies?
29. **Success criteria:** is **new-write cutover** clearly separated from **historical re-encryption completion**?
30. **Postmortem:** are discrepancies, anomalies, risk acceptances, and lessons reviewed for the next rotation?

### Key Takeaway

**Re-encrypting data when rotating a DEK** is the operation of **decrypting/verifying data under the old DEK and re-encrypting it under the new DEK**, while consistently updating **nonce, authentication tag, AAD, and key version metadata**. It **differs from KEK rewrap**: rewrap can leave the DEK and ciphertext unchanged, so it does not resolve **raw DEK exposure**. In production, you must design **readers supporting old/new versions before cutover, writers using only the new DEK, migrations using CAS/transactions, batching/idempotency, integrity verification, and plaintext minimization**. In particular, **AES-GCM never permits repeating a nonce under the same key**, and unverified plaintext must never be exposed as trusted data. **Backups, archives, replicas, and rollback needs** dictate when the old DEK can be retired or destroyed. Re-encryption does not erase copies of ciphertexts/DEKs already taken by an adversary; it must operate alongside **KMS/HSM, IAM least privilege, key inventory, auditing, incident response, and key lifecycle governance**.
